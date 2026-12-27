"""Caminhos e definições. Os segredos vivem em .env e em dados/, ambos fora do Git."""
from __future__ import annotations

import os
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parent.parent


def _ler_env() -> None:
    f = RAIZ / ".env"
    if not f.exists():
        return
    for linha in f.read_text(encoding="utf-8").splitlines():
        if "=" in linha and not linha.lstrip().startswith("#"):
            chave, valor = linha.split("=", 1)
            os.environ.setdefault(chave.strip(), valor.strip().strip('"'))


_ler_env()

DADOS = Path(os.getenv("VITAL_DADOS", RAIZ / "dados"))
FUSO = ZoneInfo(os.getenv("VITAL_FUSO", "Europe/Lisbon"))
PORTA = int(os.getenv("VITAL_PORTA", "8787"))
# Quem pode entrar: o Tailscale diz quem é a pessoa em cada pedido.
DONO = os.getenv("VITAL_DONO", "").strip().lower()
# Endereço público dentro da rede privada, para a Google saber para onde voltar.
URL = os.getenv("VITAL_URL", f"http://localhost:{PORTA}").rstrip("/")
# Só em desenvolvimento: aceita pedidos sem identidade.
LOCAL = os.getenv("VITAL_LOCAL", "") == "1"
CLAUDE = os.getenv("VITAL_CLAUDE", "claude")
MODELO = os.getenv("VITAL_MODELO", "sonnet")


def agora() -> datetime:
    return datetime.now(FUSO)


def hoje() -> date:
    return agora().date()
