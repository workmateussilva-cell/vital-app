"""O diário de 10 segundos: o que houve em cada dia. Serve para ver o que se repete nas noites a seguir."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from . import config, gripe

HABITOS = {"noitadas": "Saí à noite", "alcool": "Bebi álcool", "frio": "Apanhei frio", "viagem": "Viagem",
           "stress": "Dia de stress", "cafe": "Café depois das 15h", "ecra": "Ecrã na cama", "jantar": "Jantei muito tarde"}


def dia_corrente(agora: datetime | None = None) -> date:
    """Até às 6h ainda é a noite de ontem: uma saída marcada às 2h pertence ao dia anterior."""
    agora = agora or config.agora()
    return agora.date() - timedelta(days=1) if agora.hour < 6 else agora.date()


def ler(c, dia: str) -> list[str] | None:
    """None é «não respondeu»; uma lista vazia é «não houve nada»."""
    return (gripe._checkin(c, dia) or {}).get("diario")


def respostas(c, desde: date, ate: date) -> dict[str, set[str]]:
    saida = {}
    for r in c.execute("SELECT data FROM checkin WHERE data>=? AND data<=?", (desde.isoformat(), ate.isoformat())):
        itens = ler(c, r["data"])
        if itens is not None:
            saida[r["data"]] = set(itens)
    return saida


def guardar(c, dia: str | None, itens: list) -> str:
    hoje = dia_corrente()
    dia = dia or hoje.isoformat()
    if dia not in (hoje.isoformat(), (hoje - timedelta(days=1)).isoformat()):
        raise ValueError("Só dá para marcar hoje ou ontem.")
    # Substitui: desmarcar tem de apagar.
    gripe._juntar(c, dia, {"diario": [k for k in HABITOS if k in itens]})
    return dia


def estado(c, dia: str | None = None) -> dict:
    hoje = dia_corrente()
    ontem = (hoje - timedelta(days=1)).isoformat()
    dia = dia if dia == ontem else hoje.isoformat()
    return {"dia": dia, "hoje": hoje.isoformat(), "ontem": ontem, "itens": ler(c, dia), "opcoes": HABITOS}
