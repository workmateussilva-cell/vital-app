import json
from datetime import datetime, timedelta
from unittest import mock

from tests.test_vital import HOJE, Caso
from vital import agentes, config, db, gripe, plano, rotina


class Acordar(Caso):
    def doente(self, c):
        db.guardar(c, "perfil", {"acordar": "07:00"})
        c.execute("INSERT INTO doenca(inicio,fim,nota) VALUES(?,NULL,'')", (HOJE.isoformat(),))

    def pulseira(self, c, fim):
        s = {"data": HOJE.isoformat(), "fim": f"{HOJE}T{fim}:00+00:00"}
        c.execute("INSERT INTO sonos VALUES('s',?,?,?,1,?)", (s["data"], s["fim"], s["fim"], json.dumps(s)))

    def primeira(self, c):
        return gripe.painel(c)["dia_plano"]

    def test_o_plano_segue_a_hora_de_hoje_e_o_que_ele_disser_manda(self):
        with db.abrir() as c:
            self.doente(c)
            self.assertEqual((self.primeira(c)["acordou"], self.primeira(c)["acordou_por"]), ("07:00", "costume"))
            self.pulseira(c, "10:40")
            d = self.primeira(c)
            self.assertEqual((d["acordou_por"], d["itens"][0]["hora"]), ("pulseira", d["acordou"]))
            gripe.acordei(c, "11:15")
            self.assertEqual(self.primeira(c)["itens"][0]["hora"], "11:15")
            with self.assertRaises(ValueError):
                gripe.acordei(c, "25:00")

    def test_acordar_muito_tarde_nao_amontoa_os_passos(self):
        with db.abrir() as c:
            self.doente(c)
            gripe.acordei(c, "14:00")
            horas = [x["hora"] for x in self.primeira(c)["itens"]]
        self.assertEqual(len(horas), len(set(horas)))
        self.assertEqual(horas, sorted(horas))

    def test_deitar_e_a_hora_que_a_app_recomenda(self):
        with db.abrir() as c:
            self.doente(c)
            esperado = rotina.hora_deitar(c, HOJE)["deitar"]
            for hora in ("08:00", "11:15", "14:00"):
                gripe.acordei(c, hora)
                self.assertEqual(self.primeira(c)["itens"][-1]["hora"], esperado)

    def test_uma_sesta_nao_e_a_hora_de_deitar(self):
        self.assertFalse(plano._e_deitar({"texto": "Deitar-se meia hora"}))
        self.assertTrue(plano._e_deitar({"texto": "Deitar"}))

    def test_o_plano_da_equipa_so_tem_o_que_falta_do_dia(self):
        pedidos = []

        def claude(_, texto, **kw):
            pedidos.append(texto)
            return {"itens": [{"depois_de_acordar_min": m, "tipo": "comer", "texto": t, "detalhe": ""}
                              for m, t in ((0, "Pequeno-almoço"), (330, "Lanche"), (600, "Jantar"), (900, "Deitar"))], "resumo": "", "evitar": []}
        tarde = datetime(HOJE.year, HOJE.month, HOJE.day, 15, 0, tzinfo=config.FUSO)
        with db.abrir() as c, mock.patch.object(config, "agora", lambda: tarde), mock.patch.object(agentes, "_claude", claude):
            self.doente(c)
            gripe.acordei(c, "10:00")
            plano.gerar(c, gripe.estado(c), "pt")
            d = self.primeira(c)
        self.assertIn("10:00", pedidos[0])
        self.assertIn("15:00", pedidos[0])
        self.assertEqual([x["texto"] for x in d["itens"]], ["Lanche", "Jantar", "Deitar"])
        self.assertTrue(all(x["hora"] >= "15:00" for x in d["itens"]))

    def test_alarme_marcado_ontem_volta_a_ser_perguntado_e_o_de_hoje_manda(self):
        with db.abrir() as c:
            self.doente(c)
            c.execute("INSERT INTO sintomas(data,quando,lista,febre,nota) VALUES(?,?,?,NULL,'')",
                      ((HOJE - timedelta(days=1)).isoformat(), "x", json.dumps(["dor_peito"])))
            self.assertEqual(gripe.painel(c)["alarmes"], ["dor_peito"])
            gripe.registar(c, {"como": "melhor", "sintomas": []})
            self.assertEqual(gripe.painel(c)["alarmes"], [])

    def test_nao_pergunta_antes_de_ele_acordar(self):
        def as_(h, m):
            return mock.patch.object(config, "agora", lambda: datetime(HOJE.year, HOJE.month, HOJE.day, h, m, tzinfo=config.FUSO))
        def perguntou(c):
            return bool(c.execute("SELECT 1 FROM avisos WHERE chave LIKE 'checkin-%'").fetchone())
        with db.abrir() as c:
            self.doente(c)
            with as_(10, 0):
                gripe.lembrar(c, 10)
            self.assertFalse(perguntou(c))
            self.pulseira(c, "10:40")
            with as_(10, 45):
                gripe.lembrar(c, 10)
            self.assertFalse(perguntou(c))
            with as_(11, 30):
                gripe.lembrar(c, 11)
            self.assertTrue(perguntou(c))
