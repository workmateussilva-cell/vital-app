"""Google Health API v4: entrada com a conta Google e leitura dos dados da pulseira. Só leitura."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Iterator

from . import config

BASE = "https://health.googleapis.com/v4/users/me"
AMBITOS = ["https://www.googleapis.com/auth/googlehealth." + a + ".readonly" for a in
           ("activity_and_fitness", "health_metrics_and_measurements", "sleep", "irn", "settings")]
_LOCK = threading.RLock()
_pedidos: dict[str, tuple[str, float]] = {}


class Erro(RuntimeError):
    def __init__(self, texto: str, codigo: int = 0):
        super().__init__(texto)
        self.codigo = codigo


class PrecisaLigar(Erro):
    """Sem ligação à conta, ou a Google deixou de a aceitar."""


def _ficheiro():
    return config.DADOS / "google.json"


def ler() -> dict:
    try:
        return json.loads(_ficheiro().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def gravar(d: dict) -> None:
    f = _ficheiro()
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as h:
        json.dump(d, h)
    os.replace(tmp, f)


def volta() -> str:
    return config.URL + "/oauth/volta"


def guardar_cliente(cid: str, segredo: str) -> None:
    cid, segredo = cid.strip(), segredo.strip()
    if not cid.endswith(".apps.googleusercontent.com") or len(segredo) < 10:
        raise ValueError("O ID tem de acabar em .apps.googleusercontent.com e o segredo vem logo por baixo dele.")
    with _LOCK:
        gravar({"client_id": cid, "client_secret": segredo})


def estado() -> dict:
    d = ler()
    dias = None
    if d.get("refresh_expira"):
        dias = max(0, int((d["refresh_expira"] - time.time()) // 86400))
    return {"cliente": bool(d.get("client_id")), "ligado": bool(d.get("refresh_token")) and not d.get("recusado"),
            "recusado": bool(d.get("recusado")), "expira_dias": dias, "volta": volta()}


def endereco_entrada() -> str:
    d = ler()
    if not d.get("client_id"):
        raise PrecisaLigar("Falta guardar o ID e o segredo da Google.")
    chave, verificador = secrets.token_urlsafe(24), secrets.token_urlsafe(48)
    agora = time.time()
    for k in [k for k, v in _pedidos.items() if v[1] < agora]:
        _pedidos.pop(k, None)
    _pedidos[chave] = (verificador, agora + 900)
    desafio = base64.urlsafe_b64encode(hashlib.sha256(verificador.encode()).digest()).rstrip(b"=").decode()
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": d["client_id"], "redirect_uri": volta(), "response_type": "code", "access_type": "offline",
        "prompt": "consent", "scope": " ".join(AMBITOS), "state": chave,
        "code_challenge": desafio, "code_challenge_method": "S256"})


def _http(metodo: str, url: str, corpo: bytes | None = None, cab: dict | None = None) -> dict:
    req = urllib.request.Request(url, data=corpo, method=metodo, headers={"Accept": "application/json", **(cab or {})})
    for tentativa in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310 (endereços fixos da Google)
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            texto = e.read().decode("utf-8", "replace")[:1500]
            if e.code in (429, 500, 502, 503, 504) and tentativa < 2:
                time.sleep(2 ** tentativa)
                continue
            raise Erro(texto, e.code) from None
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            if tentativa == 2:
                raise Erro(f"sem resposta da Google ({type(e).__name__})") from None
            time.sleep(2 ** tentativa)
    raise Erro("sem resposta da Google")


def _token(campos: dict) -> dict:
    return _http("POST", "https://oauth2.googleapis.com/token", urllib.parse.urlencode(campos).encode(),
                 {"Content-Type": "application/x-www-form-urlencoded"})


def _aplicar(d: dict, r: dict) -> dict:
    d.update(access_token=r["access_token"], expira=time.time() + int(r.get("expires_in", 3600)) - 120, recusado=False)
    if r.get("refresh_token"):
        d["refresh_token"] = r["refresh_token"]
    if r.get("refresh_token_expires_in"):
        d["refresh_expira"] = time.time() + int(r["refresh_token_expires_in"])
    elif r.get("refresh_token"):
        d.pop("refresh_expira", None)
    if r.get("scope"):
        d["ambitos"] = r["scope"].split()
    return d


def concluir(codigo: str, chave: str) -> None:
    verificador, prazo = _pedidos.pop(chave, ("", 0.0))
    if not verificador or prazo < time.time():
        raise Erro("Este pedido já não é válido. Carregue outra vez em «Entrar com a Google».")
    with _LOCK:
        d = ler()
        r = _token({"client_id": d["client_id"], "client_secret": d["client_secret"], "code": codigo,
                    "redirect_uri": volta(), "grant_type": "authorization_code", "code_verifier": verificador})
        if not r.get("refresh_token"):
            raise Erro("A Google não deu acesso permanente. Tente entrar outra vez.")
        gravar(_aplicar(d, r))


def _acesso(renovar: bool = False) -> str:
    with _LOCK:
        d = ler()
        if not d.get("refresh_token") or d.get("recusado"):
            raise PrecisaLigar("A pulseira não está ligada.")
        if not renovar and d.get("expira", 0) > time.time():
            return d["access_token"]
        try:
            r = _token({"client_id": d["client_id"], "client_secret": d["client_secret"],
                        "refresh_token": d["refresh_token"], "grant_type": "refresh_token"})
        except Erro as e:
            if "invalid_grant" in str(e) or "invalid_client" in str(e):
                d["recusado"] = True
                gravar(d)
                raise PrecisaLigar("A Google pediu para entrar outra vez.") from None
            raise
        gravar(_aplicar(d, r))
        return d["access_token"]


def pedir(metodo: str, caminho: str, params: dict | None = None, corpo: dict | None = None) -> dict:
    url = BASE + caminho + ("?" + urllib.parse.urlencode(params) if params else "")
    dados = json.dumps(corpo).encode() if corpo is not None else None
    for renovar in (False, True):
        try:
            return _http(metodo, url, dados, {"Authorization": "Bearer " + _acesso(renovar),
                                              "Content-Type": "application/json"})
        except Erro as e:
            if e.codigo != 401 or renovar:
                raise
    raise Erro("a Google recusou o acesso", 401)


def pontos(tipo: str, filtro: str, tamanho: int = 1000, metodo: str = "reconcile", paginas: int = 60) -> Iterator[dict]:
    """Todos os registos de um tipo, página a página."""
    params: dict[str, Any] = {"filter": filtro, "pageSize": tamanho}
    sufixo = ":reconcile" if metodo == "reconcile" else ""
    for _ in range(paginas):
        r = pedir("GET", f"/dataTypes/{tipo}/dataPoints{sufixo}", params)
        yield from r.get("dataPoints", [])
        if not r.get("nextPageToken"):
            return
        params["pageToken"] = r["nextPageToken"]
    raise Erro(f"demasiadas páginas em {tipo}")


def _data(d) -> dict:
    return {"date": {"year": d.year, "month": d.month, "day": d.day}}


def por_dia(tipo: str, desde, ate) -> list[dict]:
    """Totais por dia civil; `ate` não entra."""
    corpo: dict[str, Any] = {"range": {"start": _data(desde), "end": _data(ate)}, "windowSizeDays": 1}
    saida: list[dict] = []
    for _ in range(20):
        r = pedir("POST", f"/dataTypes/{tipo}/dataPoints:dailyRollUp", corpo=corpo)
        saida += r.get("rollupDataPoints", [])
        if not r.get("nextPageToken"):
            break
        corpo["pageToken"] = r["nextPageToken"]
    return saida


def por_hora(tipo: str, inicio: str, fim: str, janela: str = "3600s") -> list[dict]:
    corpo: dict[str, Any] = {"range": {"startTime": inicio, "endTime": fim}, "windowSize": janela}
    saida: list[dict] = []
    for _ in range(40):
        r = pedir("POST", f"/dataTypes/{tipo}/dataPoints:rollUp", corpo=corpo)
        saida += r.get("rollupDataPoints", [])
        if not r.get("nextPageToken"):
            break
        corpo["pageToken"] = r["nextPageToken"]
    return saida


def aparelhos() -> list[dict]:
    return pedir("GET", "/pairedDevices").get("pairedDevices", [])
