import json
import os
from unittest import mock

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from tests.test_vital import Caso
from vital import avisos, config, db, push, servidor


def telemovel():
    k = ec.generate_private_key(ec.SECP256R1())
    pub = k.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    auth = os.urandom(16)
    return k, pub, auth, {"endpoint": "https://web.push.apple.com/abc", "keys": {"p256dh": push._b64(pub), "auth": push._b64(auth)}}


class Cifra(Caso):
    def setUp(self):
        super().setUp()
        p = mock.patch.object(config, "DADOS", config.Path(self.tmp.name))
        p.start()
        self.addCleanup(p.stop)

    def test_o_telemovel_consegue_ler(self):
        k, pub, auth, _ = telemovel()
        corpo = push.cifrar(b"ola", push._b64(pub), push._b64(auth))
        sal, n = corpo[:16], corpo[20]
        dele = corpo[21:21 + n]
        h = lambda s, m, i, t: HKDF(hashes.SHA256(), t, s, i).derive(m)
        partilhado = k.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), dele))
        ikm = h(auth, partilhado, b"WebPush: info\0" + pub + dele, 32)
        claro = AESGCM(h(sal, ikm, b"Content-Encoding: aes128gcm\0", 16)).decrypt(h(sal, ikm, b"Content-Encoding: nonce\0", 12), corpo[21 + n:], None)
        self.assertEqual(claro, b"ola\x02")

    def test_assinatura_verifica_com_a_chave_publica(self):
        cabecalho = push.assinatura("https://web.push.apple.com/abc")
        jwt, chave = cabecalho.removeprefix("vapid t=").split(", k=")
        a, b, c = jwt.split(".")
        s = push._bytes(c)
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), push._bytes(chave)).verify(
            encode_dss_signature(int.from_bytes(s[:32], "big"), int.from_bytes(s[32:], "big")), f"{a}.{b}".encode(), ec.ECDSA(hashes.SHA256()))
        self.assertEqual(json.loads(push._bytes(b))["aud"], "https://web.push.apple.com")

    def test_so_servicos_de_notificacoes(self):
        _, _, _, s = telemovel()
        self.assertEqual(push.valida(s)["endpoint"], s["endpoint"])
        for mau in ("http://web.push.apple.com/a", "https://exemplo.pt/a", "https://web.push.apple.com.mau.pt/a", "https://169.254.169.254/"):
            with self.assertRaises(ValueError, msg=mau):
                push.valida({**s, "endpoint": mau})

    def test_prova_recusada_nao_inscreve(self):
        _, _, _, s = telemovel()
        with mock.patch.object(push, "_entregar", return_value=403):
            with self.assertRaises(servidor.Mau):
                servidor.inscrever({"inscricao": s, "manual": True})
        self.assertFalse(avisos.avisar("sem telemóveis"))
        with db.abrir() as c:
            self.assertEqual(push.inscritos(c), [])

    def test_so_avisa_pela_app_e_esquece_o_telemovel_morto(self):
        _, _, _, s = telemovel()
        with mock.patch.object(push, "_entregar", return_value=201) as ent:
            self.assertFalse(avisos.avisar("antes"))
            servidor.inscrever({"inscricao": s, "manual": True})
            servidor.inscrever({"inscricao": s, "manual": True})  # cada toque prova outra vez
            self.assertEqual(ent.call_count, 2)
            # dentro de uma transação que já escreveu, como nos lembretes, e com a inscrição morta
            ent.return_value = 410
            with db.abrir() as c:
                db.guardar(c, "x", 1)
                self.assertFalse(avisos.avisar("depois"))

