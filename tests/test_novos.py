import json
import re
from datetime import timedelta
from pathlib import Path
from unittest import mock

from tests.test_vital import HOJE, Caso
from vital import agentes, comida, conversas, db, noites, servidor


class Noites(Caso):
    def noite(self, c, dia, dormiu, sonhos, sesta=False, n=""):
        s = {"data": dia.isoformat(), "inicio": f"{dia}T02:00:00+00:00", "fim": f"{dia}T09:00:00+00:00", "principal": not sesta,
             "minutos": dormiu, "profundo": 60, "rem": sonhos, "leve": 200, "acordado": 5, "fases": []}
        c.execute("INSERT INTO sonos VALUES(?,?,?,?,?,?)", (f"{dia}{n}", s["data"], s["inicio"], s["fim"], int(not sesta), json.dumps(s)))

    def test_cada_noite_com_os_seus_valores(self):
        with db.abrir() as c:
            self.noite(c, HOJE, 500, 140)
            self.noite(c, HOJE, 20, 0, sesta=True, n="s")
            self.noite(c, HOJE - timedelta(days=1), 300, 30)
            d = noites.para_equipa(c, HOJE)
        u = d["ultima_noite"]
        self.assertEqual((u["noite"], u["dormiu"], u["sono_dos_sonhos"], u["sestas_a_parte"]), ("noite de 25 para 26 de dezembro", "8h20", "2h20", "0h20"))
        self.assertEqual((d["noites_anteriores"][0]["dormiu"], d["noites_anteriores"][0]["sono_dos_sonhos"]), ("5h00", "0h30"))
        self.assertNotIn("aviso_sono", d)

    def test_de_madrugada_a_noite_de_hoje_nao_faltou(self):
        with db.abrir() as c:
            self.noite(c, HOJE - timedelta(days=1), 300, 30)
            d = noites.para_equipa(c, HOJE, hora=0)
        self.assertNotIn("aviso_sono", d)
        self.assertIn("madrugada", d["ultima_noite"]["qual"])

    def test_sem_a_noite_de_hoje_nao_ha_ultima(self):
        with db.abrir() as c:
            self.noite(c, HOJE - timedelta(days=1), 300, 30)
            d = noites.para_equipa(c, HOJE)
        self.assertNotIn("ultima_noite", d)
        self.assertIn("NÃO chegou", d["aviso_sono"])
        self.assertEqual(d["noite_mais_recente"]["noite"], "noite de 24 para 25 de dezembro")


class Graficos(Caso):
    def test_todos_os_valores_do_ecra_tem_grafico(self):
        app = (Path(__file__).parent.parent / "web" / "app.js").read_text(encoding="utf-8")
        nomes = re.findall(r"^  (\w+): \{ nome:", app[app.index("const M = {"):app.index("const soValor")], re.M)
        self.assertIn("sedentario", nomes)
        self.assertEqual([n for n in nomes if n not in servidor.SERIES], [])


class Entradas(Caso):
    def test_agua_so_quando_a_frase_e_so_isso(self):
        for t, ml in (("Bebi um copo de água", 250), ("já bebi 2 copos de agua.", 500), ("Bebi 330 ml de água", 330), ("bebi meio litro de água", 500)):
            self.assertEqual(conversas.agua_dita(t), ml, t)
        for t in ("Não bebi um copo de água", "Bebi um copo de vinho", "Bebi um copo de água e dói-me a cabeça, o que faço?", "Quanto devo beber?"):
            self.assertIsNone(conversas.agua_dita(t), t)
        with mock.patch.object(agentes, "responder", lambda *a, **k: self.fail("não é preciso o modelo")):
            r = conversas.enviar("Bebi dois copos de água")
        with db.abrir() as c:
            self.assertEqual(c.execute("SELECT ml FROM agua").fetchone()[0], 500)
            self.assertIn("500 ml", conversas.abrir(c, r["conversa"])["mensagens"][-1]["texto"])

    def refeicao(self, resposta):
        with mock.patch.object(servidor, "analisar_refeicao", lambda rid: None):
            rid = servidor.nova_refeicao(b"", "almoço", "2026-12-26T09:00")["id"]
        with mock.patch.object(agentes, "refeicao", lambda *a: dict(resposta)):
            servidor.analisar_refeicao(rid)
            servidor.analisar_refeicao(rid)
        return rid

    def test_agua_da_fotografia_conta_uma_vez_e_segue_a_refeicao(self):
        rid = self.refeicao({"e_comida": True, "agua_ml": 250, "nome": "Sopa"})
        with db.abrir() as c:
            self.assertEqual([tuple(r) for r in c.execute("SELECT data,ml FROM agua")], [("2026-12-26", 250)])
            copia = servidor.outra_vez(c, rid, None, None)["id"]
            servidor.acao(c, "/api/refeicao/apagar", {"id": copia})
            self.assertEqual(c.execute("SELECT COUNT(*) FROM agua").fetchone()[0], 1)
            servidor.mudar_quando(c, rid, "2026-12-25T13:00", "Almoço")
            self.assertEqual(c.execute("SELECT data FROM agua").fetchone()[0], "2026-12-25")
            servidor.acao(c, "/api/refeicao/apagar", {"id": rid})
            self.assertEqual(c.execute("SELECT COUNT(*) FROM agua").fetchone()[0], 0)

    def test_foto_so_de_agua_nao_e_refeicao(self):
        self.refeicao({"e_comida": False, "agua_ml": 500})
        with db.abrir() as c:
            self.assertEqual(c.execute("SELECT estado FROM refeicoes").fetchone()[0], "agua")
            self.assertEqual(servidor.hoje(c)["refeicoes"]["registadas"], [])
            self.assertEqual(comida.resumo(c, [])["seguidos"], 0)


class Equipa(Caso):
    def test_fontes_so_quando_usadas(self):
        for resposta, ha in (("Durma.", False), (f"Beba água.\n{agentes.MARCA}", True)):
            with mock.patch.object(agentes, "pesquisar", lambda p: ("achado", ["https://x.pt/a"])), \
                    mock.patch.object(agentes, "_claude", lambda *a, **k: resposta):
                _, r = agentes.responder("<dados>", [], "Como durmo melhor?", internet=True)
            self.assertEqual(("https://x.pt/a" in r, agentes.MARCA in r), (ha, False))
