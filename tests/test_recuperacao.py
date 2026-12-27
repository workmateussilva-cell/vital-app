from datetime import timedelta

from tests.test_vital import HOJE, Caso
from vital import analise, db, recuperacao

META = 480


class Recuperacao(Caso):
    def dormir(self, c, minutos=480, dia=HOJE):
        import json
        s = {"data": dia.isoformat(), "inicio": f"{dia}T00:00:00+00:00", "fim": f"{dia}T08:00:00+00:00", "principal": True, "minutos": minutos}
        c.execute("INSERT OR REPLACE INTO sonos VALUES(?,?,?,?,1,?)", (f"s-{dia}", dia.isoformat(), s["inicio"], s["fim"], json.dumps(s)))

    def calcular(self, c):
        return recuperacao.hoje(c, analise.estado_corpo(c, HOJE), META)

    def com(self, n=30, minutos=480, **hoje):
        with db.abrir() as c:
            self.noites(c, n, **hoje)
            self.dormir(c, minutos)
            return self.calcular(c)

    def test_dia_normal_fica_a_meio_e_melhor_que_o_costume_em_cima(self):
        r = self.com()
        self.assertEqual((r["estado"], r["faixa"], r["provisoria"]), ("pronta", "meio", False))
        self.assertEqual(self.com(variabilidade=68, pulso_repouso=52)["faixa"], "cima")

    def test_o_anel_e_a_barra_do_dia_dao_o_mesmo_numero(self):
        import json
        with db.abrir() as c:
            self.noites(c, 30)
            self.dormir(c)
            e = analise.estado_corpo(c, HOJE)
            e["carga"] = {"razao": 2.0}
            r = recuperacao.hoje(c, e, META)
            h = recuperacao.historico(c, HOJE, META, r)
        self.assertEqual(h[-1]["valor"], r["valor"])

    def test_variabilidade_baixa_e_pulso_alto_descem(self):
        normal = self.com()["valor"]
        self.assertLess(self.com(variabilidade=52)["valor"], normal)
        self.assertLess(self.com(pulso_repouso=58)["valor"], normal)
        self.assertGreater(self.com(variabilidade=72)["valor"], normal)

    def test_nunca_acima_do_que_o_estado_permite(self):
        self.assertLessEqual(self.com(minutos=300)["valor"], 66)
        self.assertLessEqual(self.com(variabilidade=30, pulso_repouso=66)["valor"], 33)

    def test_poucas_noites_calibra_e_depois_e_provisoria(self):
        r = self.com(n=2)
        self.assertEqual((r["estado"], r["valor"], r["noites"]), ("aprender", None, 2))
        r = self.com(n=5)
        self.assertEqual((r["estado"], r["provisoria"]), ("pronta", True))
        self.assertIn("provisório", r["frase"])

    def test_doente_nao_tem_percentagem(self):
        with db.abrir() as c:
            self.noites(c, 30)
            c.execute("INSERT INTO doenca(inicio,fim,nota) VALUES(?,NULL,'')", ((HOJE - timedelta(days=1)).isoformat(),))
            r = self.calcular(c)
            h = recuperacao.historico(c, HOJE, META)
        self.assertEqual((r["estado"], r["valor"], r["faixa"]), ("doente", None, "baixo"))
        self.assertEqual((h[-1]["valor"], h[-1]["doente"], len(h)), (None, True, 14))

    def test_sem_a_noite_de_hoje_usa_a_de_ontem_e_diz_qual(self):
        with db.abrir() as c:
            self.noites(c, 30, salta=(0,))
            self.assertEqual(self.calcular(c)["dia"], (HOJE - timedelta(days=1)).isoformat())

    def test_sem_variabilidade_nao_inventa(self):
        with db.abrir() as c:
            self.noites(c, 30)
            c.execute("DELETE FROM dias WHERE metrica='variabilidade' AND data=?", (HOJE.isoformat(),))
            r = self.calcular(c)
        self.assertEqual((r["estado"], r["valor"]), ("sem_dados", None))
