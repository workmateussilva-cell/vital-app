import json
from datetime import timedelta

from tests.test_vital import HOJE, Caso
from vital import agentes, db, diario, padroes, rotina


def noite(c, acorda, minutos, deitou="23:30"):
    c.execute("INSERT OR REPLACE INTO sonos(id,data,dados) VALUES(?,?,?)", (acorda.isoformat(), acorda.isoformat(), json.dumps(
        {"principal": True, "minutos": minutos, "inicio": f"{acorda - timedelta(days=1)}T{deitou}:00+00:00", "fim": f"{acorda}T07:00:00+00:00"})))


def marcar(c, dia, itens):
    c.execute("INSERT OR REPLACE INTO checkin VALUES(?,'',?)", (dia.isoformat(), json.dumps({"diario": itens})))


class Padroes(Caso):
    def test_o_dia_liga_se_a_noite_seguinte_e_so_com_dias_suficientes(self):
        with db.abrir() as c:
            for i in range(2, 14):
                d = HOJE - timedelta(days=i)
                cafe = i % 2 == 0
                marcar(c, d, ["cafe"] if cafe else [])
                noite(c, d + timedelta(days=1), 360 if cafe else 450)
            p = padroes.calcular(c, HOJE)
        self.assertEqual([(x["fator"], x["com"], x["sem"], x["bom"]) for x in p["padroes"]], [("cafe", 6, 6, False)])
        self.assertIn("dormiu menos 1h30", p["padroes"][0]["frase"])

    def test_com_poucos_dias_nao_diz_nada(self):
        with db.abrir() as c:
            for i in range(2, 6):
                marcar(c, HOJE - timedelta(days=i), ["cafe"] if i % 2 else [])
                noite(c, HOJE - timedelta(days=i - 1), 300 if i % 2 else 480)
            p = padroes.calcular(c, HOJE)
        self.assertEqual(p["padroes"], [])
        self.assertTrue(p["a_juntar"])

    def test_experiencia_uma_de_cada_vez_e_nunca_doente(self):
        ini = HOJE - timedelta(days=16)
        with db.abrir() as c:
            for i in range(-14, 15):
                noite(c, ini + timedelta(days=i + 1), 450 if i >= 0 else 380, "23:00" if i >= 0 else "02:00")
            c.execute("INSERT INTO doenca(inicio,fim) VALUES(?,NULL)", (HOJE.isoformat(),))
            with self.assertRaises(ValueError):
                padroes.comecar(c, "deitar")
            c.execute("DELETE FROM doenca")
            db.guardar(c, "experiencia", {"chave": "deitar", "inicio": ini.isoformat()})
            with self.assertRaises(ValueError):
                padroes.comecar(c, "cafe")
            e = padroes.experiencia(c, HOJE)
            self.assertEqual((e["acabou"], e["cumpridos"], e["sabidos"]), (True, 14, 14))
            self.assertIn("dormiu mais 1h10", e["resultado"][0]["frase"])
            padroes.terminar(c)
            self.assertIsNone(padroes.experiencia(c, HOJE))
            self.assertEqual(len(db.ler(c, "experiencias_antigas")), 1)


class SemAntes(Caso):
    def test_nao_comeca_sem_noites_para_comparar(self):
        with db.abrir() as c:
            with self.assertRaisesRegex(ValueError, "Faltam 5 noites"):
                padroes.comecar(c, "ecra")
            ini = diario.dia_corrente()
            for i in range(1, 6):
                noite(c, ini - timedelta(days=i - 1), 420)
            padroes.comecar(c, "ecra")


class Equipa(Caso):
    def test_o_analista_nao_rouba_as_perguntas_dos_outros(self):
        self.assertEqual(agentes.escolher("O que me faz mal?"), "analista")
        self.assertEqual(agentes.escolher("O que é que me faz mal ao sono?"), "analista")
        self.assertEqual(agentes.escolher("Porque dormi tão mal esta noite?"), "sono")
        self.assertIn("# Deitar", agentes.instrucoes("sono"))
