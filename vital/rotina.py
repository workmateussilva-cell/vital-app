"""A hora a que convém deitar e o lembrete dessa hora. Só contas."""
from __future__ import annotations

import statistics
from datetime import date, datetime, timedelta

from . import analise, config, db

MIN_NOITES = 5
# Em minutos depois do meio-dia, para a meia-noite não partir as contas.
CEDO, TARDE = 9 * 60 + 30, 12 * 60 + 30      # 21:30 e 00:30
ANTECEDENCIA, JANELA, ADORMECER = 30, 25, 20


def _depois_do_meio_dia(minutos: int) -> int:
    return (minutos - 720) % 1440


def _hm(ev: int) -> str:
    m = (ev + 720) % 1440
    return f"{m // 60:02d}:{m % 60:02d}"


def _acordar(c, dia: date) -> tuple[int, str] | None:
    escrito = str(db.ler(c, "perfil", {}).get("acordar") or "")
    try:
        h, m = escrito.replace("h", ":").split(":")[:2]
        return int(h) % 24 * 60 + int(m or 0), "a hora a que disse que acorda"
    except ValueError:
        pass
    horas = []
    for i in range(14):
        s = analise.sono(c, dia - timedelta(days=i))
        if s and s["principal"]:
            t = datetime.fromisoformat(s["fim"])
            if 4 <= t.hour < 14:
                horas.append(t.hour * 60 + t.minute)
    if len(horas) < MIN_NOITES:
        return None
    return round(statistics.median(horas)), "a hora a que tem acordado"


def hora_deitar(c, dia: date) -> dict | None:
    a = _acordar(c, dia)
    if not a:
        return None
    meta = float(db.ler(c, "prefs", {}).get("meta_sono") or 8)
    ev = _depois_do_meio_dia(round(a[0] - meta * 60 - ADORMECER))
    ev = min(TARDE, max(CEDO, ev)) // 5 * 5
    return {"deitar": _hm(ev), "acordar": _hm(_depois_do_meio_dia(a[0])), "meta": meta, "porque": a[1], "minutos": ev}


def lembrete(c, agora: datetime) -> tuple[str, str] | None:
    """(dia, texto) se for agora a altura de avisar e ainda não se avisou."""
    prefs = db.ler(c, "prefs", {})
    if prefs.get("avisos") is False or prefs.get("lembrar_deitar") is False:
        return None
    noite = (agora - timedelta(hours=12)).date()
    h = hora_deitar(c, noite)
    if not h:
        return None
    quando = h["minutos"] - ANTECEDENCIA
    calar = int(prefs.get("silencio_de", 23))
    if calar >= 18:  # o lembrete sai antes do silêncio começar
        quando = min(quando, _depois_do_meio_dia(calar * 60) - 5)
    ja = _depois_do_meio_dia(agora.hour * 60 + agora.minute)
    if not quando <= ja < quando + JANELA:
        return None
    if c.execute("SELECT 1 FROM textos WHERE tipo='deitar' AND data=?", (noite.isoformat(),)).fetchone():
        return None
    return noite.isoformat(), (f"🌙 Hoje convém deitar às {h['deitar']}\nAssim chega às {h['meta']:g} horas de sono. "
                               f"Antes, marque o seu dia em 10 segundos: {config.URL}/#diario")
