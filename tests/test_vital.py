import json
import os
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

os.environ.update(VITAL_DONO="dono@exemplo.pt", VITAL_LOCAL="")
from vital import agentes, analise, avisos, config, db, exemplo, google, relogio, servidor, sync, gripe, plano  # noqa: E402

HOJE = date(2026, 12, 26)
SONO = {"dataPointName": "users/u/dataTypes/sleep/dataPoints/1", "sleep": {
    "interval": {"startTime": "2026-12-25T23:30:00Z", "startUtcOffset": "0s", "endTime": "2026-12-26T07:30:00Z", "endUtcOffset": "0s"},
    "type": "STAGES", "metadata": {"mainSleep": True}, "stages": [
        {"startTime": "2026-12-25T23:30:00Z", "endTime": "2026-12-26T01:00:00Z", "type": "LIGHT"},
        {"startTime": "2026-12-26T01:00:00Z", "endTime": "2026-12-26T02:00:00Z", "type": "DEEP"}],
    "summary": {"minutesInSleepPeriod": "480", "minutesAsleep": "455", "minutesAwake": "25"}}}
TREINO = {"name": "users/u/dataTypes/exercise/dataPoints/9", "exercise": {
    "interval": {"startTime": "2026-12-25T18:00:00Z", "startUtcOffset": "0s", "endTime": "2026-12-25T18:40:00Z", "endUtcOffset": "0s"},
    "exerciseType": "RUNNING", "displayName": "Corrida", "activeDuration": "2280s",
    "metricsSummary": {"averageHeartRateBeatsPerMinute": "148", "distanceMillimeters": 6100000.0, "activeZoneMinutes": "40",
                       "heartRateZoneDurations": {"moderateTime": "1200s"}}}}


def d(x):
    return {"year": x.year, "month": x.month, "day": x.day}


class Caso(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        for alvo, valor in ((config, {"DADOS": Path(self.tmp.name)}),):
            for k, v in valor.items():
                p = mock.patch.object(alvo, k, v)
                p.start()
                self.addCleanup(p.stop)
        for p in (mock.patch.object(config, "hoje", lambda: HOJE),
                  mock.patch.object(config, "agora", lambda: datetime(2026, 12, 26, 10, 0, tzinfo=config.FUSO))):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)

    def noites(self, c, n=30, fim=HOJE, salta=(), **hoje):
        """n noites normais até à véspera, e hoje com os valores dados."""
        normal = {"pulso_repouso": 55, "variabilidade": 60, "respiracao": 14.5, "temp_noite": 34.0, "temp_base": 34.0, "oxigenio": 96}
        for i in range(n, -1, -1):
            if i in salta:
                continue
            for m, v in normal.items():
                db.dia(c, (fim - timedelta(days=i)).isoformat(), m, (hoje.get(m, v) if i == 0 else v + (i % 3 - 1) * (.1 if m != "temp_base" else 0)))


class Leitura(Caso):
    def test_sono_e_treino_no_formato_oficial(self):
        s = sync.ler_sono(SONO)
        self.assertEqual((s["data"], s["minutos"], s["profundo"], s["principal"]), ("2026-12-26", 455, 60, True))
        t = sync.ler_treino(TREINO)
        self.assertEqual((t["minutos"], t["pulso"], t["km"], t["zonas"]), (38, 148, 6.1, {"moderate": 20}))

    def falso(self, metodo, caminho, params=None, corpo=None):
        self.pedidos.append((metodo, caminho, params, corpo))
        if "daily-resting" in caminho:
            return {"dataPoints": [{"dailyRestingHeartRate": {"date": d(HOJE), "beatsPerMinute": "57"}}]}
        if "daily-oxygen" in caminho:
            raise google.Erro("avaria", 500)
        if "/sleep/" in caminho:
            return {"dataPoints": [SONO]}
        if "/exercise/" in caminho:
            return {"dataPoints": [TREINO]}
        if "/steps/" in caminho:
            return {"rollupDataPoints": [{"civilStartTime": {"date": d(HOJE), "time": {}}, "steps": {"countSum": "8123"}},
                                         {"civilStartTime": {"date": d(HOJE - timedelta(days=1)), "time": {}}}]}
        if "pairedDevices" in caminho:
            return {"pairedDevices": [{"deviceType": "TRACKER", "deviceVersion": "Air", "batteryLevel": 80, "lastSyncTime": "2026-12-26T09:00:00Z"}]}
        return {}

    def test_sincronizar_repete_sem_duplicar_e_um_tipo_avariado_nao_para_os_outros(self):
        self.pedidos = []
        with mock.patch.object(google, "pedir", self.falso):
            r = sync.sincronizar()
            self.assertEqual(list(r["erros"]), ["daily-oxygen-saturation"])
            sync.sincronizar()
        with db.abrir() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM sonos").fetchone()[0], 1)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM treinos").fetchone()[0], 1)
            self.assertEqual(db.serie(c, "passos", "2026-01-01", "2026-12-31"), {"2026-12-26": 8123})  # sem dados não é zero
            self.assertNotIn("daily-oxygen-saturation", db.ler(c, "historico"))
        filtros = [p[2]["filter"] for p in self.pedidos if p[2] and "sleep/" in p[1]]
        self.assertIn('sleep.interval.civil_end_time >= "2026-10-28"', filtros[0])  # 60 dias na primeira vez
        self.assertIn('>= "2026-12-20"', filtros[1])
        for p in self.pedidos:
            if p[3] and "total-calories" in p[1]:
                a, b = (date(**p[3]["range"][k]["date"]) for k in ("start", "end"))
                self.assertLessEqual((b - a).days, 14)

    def test_ligacao_recusada_fica_marcada(self):
        google.gravar({"client_id": "x", "client_secret": "y", "refresh_token": "z"})
        with mock.patch.object(google, "_http", side_effect=google.Erro('{"error":"invalid_grant"}', 400)):
            with self.assertRaises(google.PrecisaLigar):
                google.pedir("GET", "/identity")
        self.assertTrue(google.estado()["recusado"])
        self.assertFalse(google.estado()["ligado"])

    def test_entrada_google_com_pkce_e_estado_de_uso_unico(self):
        google.guardar_cliente("a.apps.googleusercontent.com", "segredo-longo")
        u = google.endereco_entrada()
        self.assertIn("code_challenge_method=S256", u)
        self.assertNotIn("writeonly", u)
        chave = urllib.parse.parse_qs(urllib.parse.urlsplit(u).query)["state"][0]
        with mock.patch.object(google, "_http", return_value={"access_token": "a", "refresh_token": "r", "expires_in": 3599, "refresh_token_expires_in": 604800}):
            google.concluir("codigo", chave)
            with self.assertRaises(google.Erro):
                google.concluir("codigo", chave)
        self.assertIn(google.estado()["expira_dias"], (6, 7))


class Regras(Caso):
    def test_sem_noites_suficientes_nao_julga(self):
        with db.abrir() as c:
            self.noites(c, 4, pulso_repouso=80, respiracao=20)
            e = analise.estado_corpo(c, HOJE)
        self.assertEqual((e["nivel"], e["alterados"]), ("aprender", []))

    def test_um_sinal_pede_calma_dois_dao_alerta(self):
        with db.abrir() as c:
            self.noites(c, pulso_repouso=62)
            self.assertEqual(analise.estado_corpo(c, HOJE)["nivel"], "calma")
            self.assertFalse([a for a in analise.avisos(c, HOJE, 10) if a["chave"].startswith("doenca")])
            db.dia(c, HOJE.isoformat(), "respiracao", 17)
            e = analise.estado_corpo(c, HOJE)
            self.assertEqual((e["nivel"], e["treino"]), ("alerta", "nada"))
            self.assertIn("doenca-2026-12-26", [a["chave"] for a in analise.avisos(c, HOJE, 10)])

    def test_dias_de_doenca_nao_contam_para_o_normal(self):
        with db.abrir() as c:
            self.noites(c, 30)
            for i in range(1, 8):
                db.dia(c, (HOJE - timedelta(days=i)).isoformat(), "pulso_repouso", 80)
            sujo = analise.normal(c, "pulso_repouso", HOJE)
            c.execute("INSERT INTO doenca(inicio,fim) VALUES('2026-12-19',NULL)")
            limpo = analise.normal(c, "pulso_repouso", HOJE)
        self.assertLess(limpo["noites"], sujo["noites"])
        self.assertAlmostEqual(limpo["centro"], 55, delta=.2)

    def test_comeca_doente_com_a_pulseira_nova(self):
        with db.abrir() as c:
            self.noites(c, 5)
            servidor.acao(c, "/api/doente", {"doente": True, "desde": "2026-12-24"})
            e = analise.estado_corpo(c, HOJE)
            self.assertEqual((e["nivel"], e["doente"]["dia"], e["noites"]), ("doente", 3, 1 + 0))
            servidor.acao(c, "/api/doente", {"doente": False})
            self.assertIsNone(analise.doenca_ativa(c))

    def test_nan_da_google_nao_parte_o_ecra(self):
        self.assertIsNone(sync._num("NaN"))
        with db.abrir() as c:
            c.execute("INSERT INTO dias VALUES(?,'temp_noite',33.9)", (config.hoje().isoformat(),))
            c.execute("INSERT INTO dias VALUES(?,'temp_base',NULL)", (config.hoje().isoformat(),))
            self.assertEqual(analise.serie(c, "temperatura", config.hoje(), config.hoje()), {})

    def test_temperatura_sem_base_da_google_nao_se_inventa(self):
        with db.abrir() as c:
            db.dia(c, HOJE.isoformat(), "temp_noite", 36)
            self.assertEqual(analise.serie(c, "temperatura", HOJE, HOJE), {})

    def test_avisos_medicos(self):
        with db.abrir() as c:
            self.noites(c, oxigenio=88)
            db.dia(c, "2026-12-25", "oxigenio", 87)
            c.execute("INSERT INTO ritmo VALUES('r1','2026-12-25')")
            c.execute("INSERT INTO sintomas(data,quando,lista,febre) VALUES('2026-12-26','x','[\"falta_ar\"]',40.5)")
            niveis = {a["chave"].split("-")[0]: a["nivel"] for a in analise.avisos(c, HOJE, 10)}
        self.assertEqual(niveis["urgente"], "urgente")
        for k in ("oxigenio", "ritmo", "febre"):
            self.assertEqual(niveis[k], "medico")

    def test_febre_em_tres_dias(self):
        with db.abrir() as c:
            for x in ("2026-12-24", "2026-12-25", "2026-12-26"):
                c.execute("INSERT INTO sintomas(data,quando,lista,febre) VALUES(?,'x','[]',38.4)", (x,))
            self.assertIn("febre-dias-2026-12-26", [a["chave"] for a in analise.avisos(c, HOJE, 10)])

    def test_noites_em_falta(self):
        with db.abrir() as c:
            self.noites(c, 30, salta=(0, 1, 2))
            self.assertEqual(analise.estado_corpo(c, HOJE)["nivel"], "sem_dados")

    def test_semana_exagerada(self):
        with db.abrir() as c:
            self.noites(c)
            for i in range(7, 35):
                db.dia(c, (HOJE - timedelta(days=i)).isoformat(), "esforco", 15)
            for i in range(7):
                db.dia(c, (HOJE - timedelta(days=i)).isoformat(), "esforco", 40)
            e = analise.estado_corpo(c, HOJE)
            self.assertEqual((e["treino"], e["carga"]["usual"]), ("leve", 105))


class Entrega(Caso):
    def test_limite_silencio_e_urgentes(self):
        enviados = []
        env = lambda t: enviados.append(t) or True  # noqa: E731
        with db.abrir() as c:
            for i, n in enumerate(["dica"] * 5 + ["medico"]):
                c.execute("INSERT INTO avisos(chave,data,quando,nivel,titulo,texto,porque) VALUES(?,?,?,?,?,?,'')", (str(i), "2026-12-26", "x", n, n, ""))
            self.assertEqual(avisos.entregar(c, HOJE, 2, env), 0)
            self.assertEqual(avisos.entregar(c, HOJE, 10, env), 4)
            self.assertIn("medico", enviados[0])
            self.assertEqual(avisos.entregar(c, HOJE, 11, env), 0)
            c.execute("INSERT INTO avisos(chave,data,quando,nivel,titulo,texto,porque) VALUES('u','2026-12-26','x','urgente','u','','')")
            self.assertEqual(avisos.entregar(c, HOJE, 2, env), 1)

    def test_claude_em_baixo_nao_para_os_avisos(self):
        google.gravar({"client_id": "x", "refresh_token": "z"})
        with db.abrir() as c:
            self.noites(c, pulso_repouso=66, respiracao=18)
        with mock.patch.object(sync, "sincronizar"), mock.patch.object(agentes, "_claude", side_effect=agentes.Indisponivel("quota")):
            relogio.volta()
        with db.abrir() as c:
            self.assertTrue(c.execute("SELECT 1 FROM avisos WHERE chave LIKE 'doenca%'").fetchone())
            self.assertFalse(c.execute("SELECT 1 FROM textos").fetchone())


class Agentes(Caso):
    def test_encaminhar(self):
        for p, a in (("Que treino faço hoje?", "treinador"), ("O que devia jantar?", "nutricionista"), ("Dormi mal", "sono"),
                     ("Estou com tosse e febre", "vigia"), ("Então, como vai isso?", "coordenador")):
            self.assertEqual(agentes.escolher(p), a, p)

    def test_urgencia_nunca_chega_ao_modelo(self):
        with mock.patch.object(agentes, "_claude", side_effect=AssertionError):
            self.assertIn("112", agentes.responder("", [], "estou com dor no peito")[1])
            self.assertIn("1411", agentes.responder("", [], "penso em suicídio")[1])

    def test_skills_existem_e_regras_base_em_todos(self):
        for a in agentes.equipa():
            self.assertIn("Não fazes diagnósticos", agentes.instrucoes(a))

    def test_contexto_nao_leva_segredos(self):
        google.gravar({"client_secret": "SEGREDO", "refresh_token": "SEGREDO"})
        with db.abrir() as c:
            self.noites(c)
            self.assertNotIn("SEGREDO", agentes.contexto(c, HOJE))


class Equipa(Caso):
    def test_criar_mudar_e_repor_sem_tocar_nos_originais(self):
        original = agentes.instrucoes("sono")
        agentes.gravar_skill({"nome": "Alongamentos", "texto": "Propõe alongamentos simples."})
        novo = agentes.gravar_agente({"nome": "Fisio\n---", "papel": "Dores", "texto": "Cuidas de dores e lesões.",
                                      "skills": ["alongamentos", "base", "nao-existe"], "palavras": "joelho"})
        self.assertEqual(agentes.equipa()[novo]["skills"], ["alongamentos"])
        self.assertEqual(agentes.escolher("o meu joelho"), novo)
        self.assertIn("alongamentos simples", agentes.instrucoes(novo))
        agentes.gravar_agente({"id": "sono", "nome": "Sono", "papel": "Noites", "texto": "Falas só de sestas."})
        self.assertIn("sestas", agentes.instrucoes("sono"))
        agentes.repor("agentes", "sono")
        self.assertEqual(agentes.instrucoes("sono"), original)
        for mau in ({"id": "base", "texto": "x" * 20}, {"id": "../fora", "texto": "x" * 20}):
            self.assertRaises(ValueError, agentes.gravar_skill, mau)
        agentes.repor("agentes", novo)
        agentes.repor("skills", "alongamentos")


class Gripe(Caso):
    def test_doenca_plano_recaida_e_antibiotico_que_sobrou(self):
        with db.abrir() as c:
            servidor.acao(c, "/api/checkin", {"como": "melhor", "doente": True, "desde": "2026-12-24", "causas": ["frio", "alcool", "x"]})
            c.execute("UPDATE checkin SET data='2026-12-25'")
            servidor.acao(c, "/api/checkin", {"como": "pior", "antibiotico": "sobra", "febre": "38,4"})
            primeiro = gripe.painel(c)["plano"][0]["id"]
            servidor.acao(c, "/api/gripe/feito", {"id": primeiro, "sim": True})
            g = gripe.painel(c)
            self.assertEqual((g["fase"], g["ativa"]["dia"]), ("doente", 3))
            self.assertTrue(next(x for x in g["plano"] if x["id"] == primeiro)["feito"])
            self.assertEqual(g["episodios"][0]["causas"], ["Frio", "Álcool"])
            chaves = [a["chave"].split("-")[0] for a in gripe.avisos(c, HOJE)]
            self.assertIn("recaida", chaves)
            self.assertIn("antibiotico", chaves)
            c.execute("UPDATE doenca SET fim='2026-12-25'")
            self.assertEqual(gripe.painel(c)["fase"], "regresso")

    def test_pergunta_diaria_so_uma_vez_e_saidas_sem_doenca(self):
        with db.abrir() as c:
            servidor.acao(c, "/api/gripe/causas", {"causas": ["alcool", "noitadas"]})
            servidor.acao(c, "/api/gripe/causas", {"causas": ["frio"]})
            self.assertEqual(len(gripe.painel(c)["hoje"]["causas"]), 3)
            self.assertIn("prevenir", [a["chave"].split("-")[0] for a in gripe.avisos(c, HOJE)])
            servidor.acao(c, "/api/doente", {"doente": True})
            gripe.lembrar(c, 13)  # sem saber a que horas acordou, espera pelo início da tarde
            gripe.lembrar(c, 13)
            self.assertEqual(c.execute("SELECT COUNT(*) n FROM avisos WHERE chave LIKE 'checkin-%'").fetchone()["n"], 1)

    def test_remedio_lembra_uma_vez_e_nao_depois_de_tomado(self):
        enviados = []
        with db.abrir() as c:
            servidor.acao(c, "/api/remedio", {"nome": "Ben-u-ron", "dose": "1", "horas": ["14:00", "22:00", "99:00"]})
            agora = config.agora().replace(hour=14, minute=4)
            plano.lembretes(c, agora, lambda t: enviados.append(t) or True)
            plano.lembretes(c, agora, lambda t: enviados.append(t) or True)
            self.assertEqual(len(enviados), 1)
            rid = plano.remedios(c)[0]["id"]
            servidor.acao(c, "/api/gripe/feito", {"id": f"r-{rid}-22:00", "sim": True})
            plano.lembretes(c, agora.replace(hour=22), lambda t: enviados.append(t) or True)
            self.assertEqual(len(enviados), 1)

    def test_misturas_outro_sintoma_e_prefs_que_nao_se_perdem(self):
        with db.abrir() as c:
            servidor.acao(c, "/api/checkin", {"como": "pior", "medicacao": "Cetirizina, Claritine, Sudafed, Panadol", "sintomas": ["dor_peito"], "outro": "tenho falta de ar"})
            a = {x["chave"].split("-")[0]: x["nivel"] for x in gripe.avisos(c, config.hoje())}
            self.assertEqual((a["antihistaminico"], a["descongestionante"], a["outro"]), ("atencao", "medico", "urgente"))
            self.assertNotIn("paracetamol", a)  # só um
            servidor.acao(c, "/api/prefs", {"lingua": "en", "silencio_de": 22})
            servidor.acao(c, "/api/perfil", {"altura": "180"})
            p = db.ler(c, "prefs", {})
            self.assertEqual((p["lingua"], p["silencio_de"]), ("en", 22))

    def test_urgencia_em_ingles_e_antibiotico_que_sobrou(self):
        for frase in ("I can’t breathe", "I cannot breathe", "my chest hurts", "chest tightness since morning"):
            self.assertIn("112", agentes.urgencia(frase) or "", frase)
        with db.abrir() as c:
            servidor.acao(c, "/api/checkin", {"como": "pior", "antibiotico": "sobra"})
            servidor.acao(c, "/api/remedio", {"nome": "Amoxicilina", "horas": ["14:00"]})
            self.assertEqual(plano.lembretes(c, config.agora().replace(hour=14, minute=1), lambda t: True), 0)

    def test_anexos_pelo_conteudo_e_nunca_pelo_nome(self):
        self.assertEqual(servidor.novo_anexo(b"%PDF-1.4 x", "../a.jpg")["tipo"], "application/pdf")
        self.assertEqual(servidor.novo_anexo("ana;1".encode(), "a.csv")["tipo"], "text/plain")
        self.assertRaises(servidor.Mau, servidor.novo_anexo, b"MZ\x90\x00\xff\xfe", "a.pdf")


class Http(Caso):
    def setUp(self):
        super().setUp()
        self.s = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Pedido)
        threading.Thread(target=self.s.serve_forever, daemon=True).start()
        self.addCleanup(self.s.server_close)
        self.addCleanup(self.s.shutdown)

    def pedir(self, rota, corpo=None, **cab):
        dados = corpo if isinstance(corpo, bytes) else json.dumps(corpo).encode() if corpo is not None else None
        r = urllib.request.Request(f"http://127.0.0.1:{self.s.server_port}{rota}", data=dados, headers={k.replace("_", "-"): v for k, v in cab.items()})
        try:
            with urllib.request.urlopen(r, timeout=10) as x:
                return x.status, json.loads(x.read() or b"{}") if "json" in x.headers["Content-Type"] else x.read()
        except urllib.error.HTTPError as e:
            c = e.read()
            return e.code, json.loads(c) if c.startswith(b"{") else c

    DONO = {"Tailscale_User_Login": "dono@exemplo.pt", "X_Vital": "1"}

    def test_so_o_dono_entra(self):
        self.assertEqual(self.pedir("/api/hoje")[0], 403)
        self.assertEqual(self.pedir("/")[0], 403)
        self.assertEqual(self.pedir("/api/hoje", Tailscale_User_Login="outro@exemplo.pt")[0], 403)
        self.assertEqual(self.pedir("/api/hoje", **self.DONO)[0], 200)
        self.assertEqual(self.pedir("/api/agua", {"ml": 250}, Tailscale_User_Login="dono@exemplo.pt")[0], 403)
        self.assertEqual(self.pedir("/../vital/config.py", **self.DONO)[0], 404)

    def test_exemplo_nunca_toca_nos_dados_reais(self):
        ex = {**self.DONO, "X_Vital_Exemplo": "1"}
        self.assertTrue(self.pedir("/api/hoje", **ex)[1]["exemplo"])
        self.assertEqual(self.pedir("/api/agua", {"ml": 500}, **ex)[0], 200)
        real = self.pedir("/api/hoje", **self.DONO)[1]
        self.assertEqual((real["agua"]["bebido"], real["corpo"]["nivel"]), (0, "sem_dados"))
        self.assertEqual(self.pedir("/api/perguntar", {"texto": "olá"}, **ex)[0], 422)

    def test_refeicao_do_principio_ao_fim(self):
        res = {"e_comida": True, "nome": "Sopa", "alimentos": [], "kcal_min": 150, "kcal_max": 220, "proteina_g": 6, "hidratos_g": 20,
               "gordura_g": 5, "legumes": True, "avaliacao": "boa", "comentario": "", "melhorar": "", "duvida": "azeite"}
        with mock.patch.object(agentes, "_claude", return_value=res):
            cod, r = self.pedir("/api/refeicao", b"\xff\xd8\xff" + b"0" * 50, X_Nota="sopa%20da%20av%C3%B3", **self.DONO)
            self.assertEqual(cod, 201)
            for _ in range(50):
                x = self.pedir("/api/comida", **self.DONO)[1]["refeicoes"][0]
                if x["estado"] != "a_ver":
                    break
                time.sleep(.05)
        self.assertEqual((x["estado"], x["nome"], x["nota"], x["foto"]), ("pronta", "Sopa", "sopa da avó", True))
        self.assertEqual(self.pedir(f"/api/foto/{r['id']}", **self.DONO)[0], 200)
        self.pedir("/api/refeicao/corrigir", {"id": r["id"], "kcal": 300}, **self.DONO)
        self.assertEqual(self.pedir("/api/hoje", **self.DONO)[1]["refeicoes"]["kcal"], [300, 300])
        self.pedir("/api/refeicao/apagar", {"id": r["id"]}, **self.DONO)
        self.assertEqual(list((config.DADOS / "fotos").iterdir()), [])

    def test_valores_absurdos_recusados(self):
        for rota, p in (("/api/agua", {"ml": -5}), ("/api/sintomas", {"febre": "390"}), ("/api/perfil", {"peso": "9"}),
                        ("/api/doente", {"doente": True, "desde": "2030-01-01"}), ("/api/refeicao", b"")):
            self.assertEqual(self.pedir(rota, p, **self.DONO)[0], 422, rota)

    def test_todos_os_ecras_com_exemplo(self):
        ex = {**self.DONO, "X_Vital_Exemplo": "1"}
        for r in ["/api/hoje", "/api/pulso", "/api/treino", "/api/comida", "/api/conversa", "/api/definicoes"] + [f"/api/serie?m={m}" for m in servidor.SERIES]:
            self.assertEqual(self.pedir(r, **ex)[0], 200, r)
        exemplo.criar("alerta")
        self.assertEqual(self.pedir("/api/hoje", **ex)[1]["corpo"]["nivel"], "alerta")


if __name__ == "__main__":
    unittest.main()
