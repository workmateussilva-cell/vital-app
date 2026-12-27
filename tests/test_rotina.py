import json
from datetime import datetime, timedelta

from tests.test_vital import HOJE, Caso
from vital import config, db, diario, gripe, rotina

ONTEM = (HOJE - timedelta(days=1)).isoformat()


def agora(h, m=0, dia=HOJE):
    return datetime(dia.year, dia.month, dia.day, h, m, tzinfo=config.FUSO)


class Diario(Caso):
    def test_de_madrugada_conta_para_ontem(self):
        self.assertEqual(diario.dia_corrente(agora(2)).isoformat(), ONTEM)
        self.assertEqual(diario.dia_corrente(agora(6)), HOJE)

    def test_nao_houve_nada_e_diferente_de_nao_responder_e_desmarcar_apaga(self):
        with db.abrir() as c:
            self.assertIsNone(diario.ler(c, HOJE.isoformat()))
            diario.guardar(c, None, ["cafe", "inventado"])
            self.assertEqual(diario.ler(c, HOJE.isoformat()), ["cafe"])
            diario.guardar(c, None, [])
            self.assertEqual(diario.ler(c, HOJE.isoformat()), [])
            with self.assertRaises(ValueError):
                diario.guardar(c, "2026-12-01", [])

    def test_dizer_como_esta_nao_apaga_o_que_houve_nem_o_diario_responde_por_ele(self):
        with db.abrir() as c:
            diario.guardar(c, None, ["alcool"])
            self.assertFalse(gripe.painel(c)["respondeu"])
            gripe.registar(c, {"como": "assim", "causas": ["frio"]})
            gripe.registar(c, {"como": "bem"})
            d = gripe._checkin(c, HOJE.isoformat())
        self.assertEqual((d["causas"], d["diario"]), (["frio"], ["alcool"]))
        self.assertEqual(gripe._causas(d), {"frio", "alcool"})


class Deitar(Caso):
    def test_hora_a_partir_do_acordar_e_lembra_uma_vez(self):
        with db.abrir() as c:
            self.assertIsNone(rotina.hora_deitar(c, HOJE))
            db.guardar(c, "perfil", {"acordar": "08:00"})
            h = rotina.hora_deitar(c, HOJE)
            self.assertEqual(h["deitar"], "23:40")
            self.assertIsNone(rotina.lembrete(c, agora(21)))
            # o silêncio começa às 23h: o lembrete das 23:10 sai antes
            r = rotina.lembrete(c, agora(22, 56))
            self.assertEqual(r[0], HOJE.isoformat())
            self.assertIn("23:40", r[1])
            c.execute("INSERT INTO textos VALUES(?,'deitar','',?)", (r[0], r[1]))
            self.assertIsNone(rotina.lembrete(c, agora(22, 58)))

    def test_desligado_e_sem_passar_do_limite(self):
        with db.abrir() as c:
            db.guardar(c, "perfil", {"acordar": "11:30"})
            self.assertEqual(rotina.hora_deitar(c, HOJE)["deitar"], "00:30")
            db.guardar(c, "prefs", {"lembrar_deitar": False})
            self.assertIsNone(rotina.lembrete(c, agora(22, 56)))
