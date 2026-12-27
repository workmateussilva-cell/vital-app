import sqlite3
import threading
import time
from datetime import datetime
from unittest import mock

from tests.test_vital import Caso
from vital import agentes, comida, config, conversas, db, servidor


def falsa(*a, **k):
    k.get("fase", lambda f: None)("A escrever a resposta")
    return "coordenador", "Resposta a: " + a[2]


class Conversas(Caso):
    def esperar(self, mid):
        for _ in range(200):
            with db.abrir() as c:
                e = c.execute("SELECT estado FROM conversa WHERE id=?", (mid,)).fetchone()
            if not e or e["estado"] != "a_responder":
                return
            time.sleep(.05)
        self.fail("ficou a responder")

    def abrir(self, cid=None):
        with db.abrir() as c:
            return conversas.abrir(c, cid)

    def test_grava_a_pergunta_antes_de_haver_resposta(self):
        solta = threading.Event()
        def lenta(*a, **k):
            solta.wait(10)
            return falsa(*a, **k)
        with mock.patch.object(agentes, "responder", lenta):
            r = conversas.enviar("Porque estou cansado?", chave="abc")
            self.assertEqual(self.abrir()["mensagens"][0]["estado"], "a_responder")
            self.assertEqual(conversas.enviar("Porque estou cansado?", chave="abc"), r)
            solta.set()
            self.esperar(r["id"])
        self.assertEqual([m["quem"] for m in self.abrir()["mensagens"]], ["eu", "coordenador"])

    def test_historico_procura_nome_e_apagar(self):
        with mock.patch.object(agentes, "responder", falsa):
            a = conversas.enviar("Sono de ontem")
            self.esperar(a["id"])
            b = conversas.enviar("Treino de hoje", ia="profunda")
            self.esperar(b["id"])
        self.assertNotEqual(a["conversa"], b["conversa"])
        with db.abrir() as c:
            self.assertEqual(len(conversas.lista(c)), 2)
            self.assertEqual([x["id"] for x in conversas.lista(c, "sono")], [a["conversa"]])
            conversas.renomear(c, a["conversa"], "Noites")
            conversas.apagar(c, b["conversa"])
            self.assertEqual([x["titulo"] for x in conversas.lista(c)], ["Noites"])
        self.assertEqual(self.abrir(0)["mensagens"], [])

    def test_falha_repete_e_retoma_uma_so_vez(self):
        def nao(*a, **k):
            raise agentes.Indisponivel("Sem quota.")
        with mock.patch.object(agentes, "responder", nao):
            r = conversas.enviar("Olá")
            self.esperar(r["id"])
        self.assertEqual(self.abrir()["mensagens"][0]["estado"], "falhou")
        with mock.patch.object(agentes, "responder", falsa):
            conversas.repetir(r["id"])
            self.esperar(r["id"])
        self.assertEqual(len(self.abrir()["mensagens"]), 2)
        with db.abrir() as c:
            c.execute("UPDATE conversa SET estado='a_responder' WHERE id=?", (r["id"],))
        with mock.patch.object(conversas, "_lancar", lambda mid: None):
            conversas.retomar()
            self.assertEqual(self.abrir()["mensagens"][0]["estado"], "a_responder")
            conversas.retomar()
            self.assertEqual(self.abrir()["mensagens"][0]["estado"], "falhou")

    def test_base_antiga_ganha_uma_conversa(self):
        c = sqlite3.connect(db.caminho())
        c.executescript("CREATE TABLE conversa(id INTEGER PRIMARY KEY, quando TEXT, quem TEXT, texto TEXT);"
                        "INSERT INTO conversa VALUES(1,'2026-12-26T09:00:00+00:00','eu','Pergunta antiga');"
                        "INSERT INTO conversa VALUES(2,'2026-12-26T09:01:00+00:00','sono','Resposta antiga');")
        c.commit()
        c.close()
        d = self.abrir()
        self.assertEqual((d["titulo"], len(d["mensagens"])), ("Pergunta antiga", 2))


class Comida(Caso):
    def test_dia_passado_repetir_e_lembrar(self):
        with mock.patch.object(servidor, "analisar_refeicao", lambda rid: None):
            a = servidor.nova_refeicao(b"", "sopa", "2026-12-25T20:30")
            for mau in ("2026-12-27T12:00", "2026-10-01T12:00", "ontem"):
                with self.assertRaises(servidor.Mau):
                    servidor.nova_refeicao(b"", "sopa", mau)
        with db.abrir() as c:
            c.execute("UPDATE refeicoes SET estado='pronta', dados=? WHERE id=?", ('{"nome":"Sopa","kcal_min":100,"kcal_max":200}', a["id"]))
            servidor.outra_vez(c, a["id"], None, None)
            d = servidor.comida(c)
        self.assertEqual([r["tipo"] for r in d["refeicoes"]], ["Pequeno-almoço", "Jantar"])
        self.assertEqual((d["seguidos"], d["costume"][0]["vezes"], len(d["semana"])), (2, 2, 7))

    def test_lembrete_uma_vez_e_so_se_faltar(self):
        enviados = []
        envia = lambda t: enviados.append(t) or True
        hora = lambda h, m: datetime(2026, 12, 26, h, m, tzinfo=config.FUSO)
        with db.abrir() as c:
            self.assertEqual(comida.lembrar(c, hora(14, 40), envia), 1)
            self.assertEqual(comida.lembrar(c, hora(14, 50), envia), 0)
            c.execute("INSERT INTO refeicoes(data,quando,estado,dados,tipo) VALUES('2026-12-26',?,'pronta','{}','Jantar')", (hora(20, 0).isoformat(),))
            self.assertEqual(comida.lembrar(c, hora(21, 5), envia), 0)
            db.guardar(c, "prefs", {"lembrar_refeicoes": False})
            self.assertEqual(comida.lembrar(c, hora(10, 31), envia), 0)
        self.assertIn("almoço", enviados[0])
