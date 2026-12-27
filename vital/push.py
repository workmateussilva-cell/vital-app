"""Notificações da própria app (Web Push): o servidor cifra o texto e entrega-o ao telemóvel pela Google, Apple ou Microsoft.

Segue a RFC 8291 (cifra) e a RFC 8292 (VAPID, a assinatura do servidor).
"""
from __future__ import annotations

import base64
import json
import logging
import os
import re
import sqlite3
import struct
import time
import urllib.error
import urllib.parse
import urllib.request

from . import config, db

log = logging.getLogger("vital.push")
# O endereço vem do telemóvel: só se envia para os serviços de notificações conhecidos.
SERVICOS = ("web.push.apple.com", "fcm.googleapis.com", "updates.push.services.mozilla.com", ".notify.windows.com")


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _bytes(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _publica(chave) -> bytes:
    from cryptography.hazmat.primitives import serialization as s
    return chave.public_key().public_bytes(s.Encoding.X962, s.PublicFormat.UncompressedPoint)


def _chave():
    """A chave do servidor, criada uma vez. Fica fora da base para não ir nas cópias descarregadas."""
    from cryptography.hazmat.primitives import serialization as s
    from cryptography.hazmat.primitives.asymmetric import ec
    f = config.DADOS / "vapid.pem"
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        pem = ec.generate_private_key(ec.SECP256R1()).private_bytes(s.Encoding.PEM, s.PrivateFormat.PKCS8, s.NoEncryption())
        with os.fdopen(os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as x:
            x.write(pem)
    return s.load_pem_private_key(f.read_bytes(), None)


def chave_publica() -> str:
    try:
        return _b64(_publica(_chave()))
    except ImportError:
        return ""


def cifrar(texto: bytes, p256dh: str, auth: str) -> bytes:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    hkdf = lambda sal, material, info, n: HKDF(hashes.SHA256(), n, sal, info).derive(material)
    dele = _bytes(p256dh)
    meu = ec.generate_private_key(ec.SECP256R1())
    minha = _publica(meu)
    partilhado = meu.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), dele))
    ikm = hkdf(_bytes(auth), partilhado, b"WebPush: info\0" + dele + minha, 32)
    sal = os.urandom(16)
    cek = hkdf(sal, ikm, b"Content-Encoding: aes128gcm\0", 16)
    nonce = hkdf(sal, ikm, b"Content-Encoding: nonce\0", 12)
    return sal + struct.pack("!IB", 4096, len(minha)) + minha + AESGCM(cek).encrypt(nonce, texto + b"\x02", None)


def assinatura(endereco: str) -> str:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
    chave = _chave()
    u = urllib.parse.urlsplit(endereco)
    corpo = (_b64(b'{"typ":"JWT","alg":"ES256"}') + "." +
             _b64(json.dumps({"aud": f"{u.scheme}://{u.netloc}", "exp": int(time.time()) + 12 * 3600, "sub": config.URL}).encode()))
    r, s = decode_dss_signature(chave.sign(corpo.encode(), ec.ECDSA(hashes.SHA256())))
    return f"vapid t={corpo}.{_b64(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}, k={_b64(_publica(chave))}"


def valida(s) -> dict:
    """A inscrição que o telemóvel manda, ou ValueError."""
    try:
        endereco, p256dh, auth = str(s["endpoint"]), str(s["keys"]["p256dh"]), str(s["keys"]["auth"])
        u = urllib.parse.urlsplit(endereco)
        casa = u.scheme == "https" and any(u.hostname == d or (d[0] == "." and u.hostname.endswith(d)) for d in SERVICOS)
        if not casa or len(endereco) > 1000 or len(_bytes(p256dh)) != 65 or len(_bytes(auth)) != 16:
            raise ValueError
    except (KeyError, TypeError, ValueError, AttributeError):
        raise ValueError("Este telemóvel não deu uma inscrição de notificações válida.") from None
    return {"endpoint": endereco, "keys": {"p256dh": p256dh, "auth": auth}}


def _entregar(s: dict, dados: bytes) -> int:
    req = urllib.request.Request(s["endpoint"], data=cifrar(dados, **s["keys"]), method="POST", headers={
        "Authorization": assinatura(s["endpoint"]), "Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream",
        "TTL": "43200", "Urgency": "high"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:  # noqa: S310 (só os serviços de SERVICOS)
            return r.status
    except urllib.error.HTTPError as e:
        log.warning("notificação recusada: %s %s", e.code, e.read()[:200].decode("utf-8", "replace"))
        return e.code


def inscritos(c) -> list[dict]:
    return db.ler(c, "push", []) or []


def enviar(texto: str, para: list[dict]) -> bool:
    """Verdadeiro se pelo menos um telemóvel a recebeu. As inscrições que já não existem saem da lista."""
    # O endereço no texto não se lê bem numa notificação; na notificação toca-se e abre o ecrã certo.
    ecra = re.search(r"#(comida|recuperar|falar|sono|diario)\b", texto)
    ecra = ecra[1] if ecra else "recuperar" if "💊" in texto or "Como está hoje" in texto else "hoje"
    texto = re.sub(r"\s*(?:Responda em )?https?://\S+?(?=:?\s|:?$)", "", texto).strip().rstrip(":") or texto
    titulo, _, corpo = texto.partition("\n")
    if not corpo or len(titulo) > 60:  # o título é curto: o resto não se pode perder
        titulo, corpo = "Vital", texto
    dados = json.dumps({"titulo": titulo[:120], "corpo": corpo.strip()[:900], "ecra": ecra}, ensure_ascii=False).encode()
    chegou, mortos = False, set()
    for s in para:
        try:
            estado = _entregar(s, dados)
        except Exception as e:  # noqa: BLE001 (o endereço é secreto: nunca o escrever no registo)
            log.warning("notificação falhou: %s", type(e).__name__)
            continue
        if estado in (404, 410):
            mortos.add(s["endpoint"])
        elif 200 <= estado < 300:
            chegou = True
    if mortos:
        _esquecer(mortos)
    return chegou


def _esquecer(mortos: set[str]) -> None:
    # Pode vir de dentro dos lembretes, com a base ocupada: não se espera, limpa-se noutra vez.
    c = sqlite3.connect(db.caminho(), timeout=0.2)
    c.row_factory = sqlite3.Row
    try:
        with c:
            db.guardar(c, "push", [s for s in inscritos(c) if s["endpoint"] not in mortos])
    except sqlite3.OperationalError:
        pass
    finally:
        c.close()
