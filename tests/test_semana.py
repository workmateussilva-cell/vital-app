from datetime import timedelta
from unittest import mock

from tests.test_vital import HOJE, Caso
from vital import config, db, push, semana


class Semana(Caso):
    def test_compara_sem_contar_o_dia_a_meio(self):
        with db.abrir() as c:
            for i in range(14):
                d = (HOJE - timedelta(days=i)).isoformat()
                db.dia(c, d, "passos", 100 if i == 0 else 8000 if i <= 7 else 6000)
            l = {x["id"]: x for x in semana.comparar(c, HOJE)}
        self.assertEqual((l["passos"]["agora"], l["passos"]["antes"], l["passos"]["dias"]), (8000, 6000, 7))
        self.assertIsNone(l["sono"]["agora"])

    def test_noite_com_sesta_e_poucos_dias(self):
        import json
        with db.abrir() as c:
            for i, (ident, principal, minutos) in enumerate([("n", True, 420), ("s", False, 60)]):
                c.execute("INSERT INTO sonos(id,data,dados) VALUES(?,?,?)", (ident, HOJE.isoformat(), json.dumps({"principal": principal, "minutos": minutos})))
            for i in (0, 7, 8, 9, 10):
                db.dia(c, (HOJE - timedelta(days=i)).isoformat(), "variabilidade", 50)
            l = {x["id"]: x for x in semana.comparar(c, HOJE)}
        self.assertEqual(l["sono"]["agora"], 420)  # a sesta fica de fora
        self.assertIsNone(l["variabilidade"]["antes"])  # um dia não se compara com uma semana

    def test_passos_do_telemovel_nao_se_comparam(self):
        with db.abrir() as c:
            for i in range(1, 15):
                db.dia(c, (HOJE - timedelta(days=i)).isoformat(), "passos", 5000 if i > 5 else 9000)
            db.dia(c, (HOJE - timedelta(days=5)).isoformat(), "pulso_repouso", 55)
            l = {x["id"]: x for x in semana.comparar(c, HOJE)}
        self.assertEqual((l["passos"]["agora"], l["passos"]["dias"], l["passos"]["antes"]), (9000, 4, None))

    def test_a_notificacao_abre_o_ecra_certo_e_sem_endereco(self):
        visto = []
        with mock.patch.object(push, "_entregar", lambda s, d: visto.append(d) or 201):
            for t in (f"Falta o almoço. Uma fotografia chega: {config.URL}/#comida", "💊 08:00: Exemplo"):
                push.enviar(t, [{}])
        import json
        a, b = (json.loads(x) for x in visto)
        self.assertEqual((a["ecra"], b["ecra"]), ("comida", "recuperar"))
        self.assertNotIn("http", a["corpo"])
        self.assertIn("fotografia chega", a["corpo"])
