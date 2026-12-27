from unittest import mock

from tests.test_vital import HOJE, Caso
from vital import db, google, memoria, painel, sync


class Memoria(Caso):
    def test_so_o_que_ele_escreveu_e_o_apagado_nao_volta(self):
        r, f = memoria.extrair("Feito.\n[lembrar: Não come peixe]\n[lembrar: Toma comprimidos de ferro]", "não gosto de peixe")
        self.assertEqual((r, f), ("Feito.", ["Não come peixe"]))
        with db.abrir() as c:
            self.assertTrue(memoria.juntar(c, "Não come peixe", "conversa"))
            self.assertFalse(memoria.juntar(c, "não come  peixe.", "conversa"))
            memoria.apagar(c, memoria.lista(c)[0]["id"])
            self.assertFalse(memoria.juntar(c, "Não come peixe", "conversa"))
            memoria.guardar(c, None, "Não come peixe")  # escrito por ele, volta
            self.assertIn("Não come peixe", memoria.texto(c))


class Finos(Caso):
    def test_amostras_entram_na_noite_certa(self):
        def falso(tipo, filtro, *a, **k):
            t = lambda h: {"physicalTime": h, "utcOffset": "0s"}
            yield {"oxygenSaturation": {"sampleTime": t("2026-12-26T02:00:00Z"), "percentage": 96.0}}
            yield {"oxygenSaturation": {"sampleTime": t("2026-12-26T15:00:00Z"), "percentage": 98.0}}

        from tests.test_vital import SONO
        with db.abrir() as c:
            s = sync.ler_sono(SONO)
            c.execute("INSERT INTO sonos VALUES(?,?,?,?,?,?)", (s["id"], s["data"], s["inicio"], s["fim"], 1, __import__("json").dumps(s)))
            with mock.patch.object(google, "pontos", falso):
                self.assertEqual(sync._amostras(c, "oxygen-saturation", HOJE), 2)
            n = painel.noite(c, None)["noite"]
        self.assertEqual([v for _, v in n["spo2"]], [96.0])
