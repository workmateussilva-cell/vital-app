"""O diário do que come: em que refeição, o que falta hoje, o costume e um lembrete discreto."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from . import config, db

TIPOS = ("Pequeno-almoço", "Almoço", "Lanche", "Jantar")
# A que horas se lembra, se ainda não houver registo. O lanche não se pede.
LEMBRAR = {"Pequeno-almoço": 10 * 60 + 30, "Almoço": 14 * 60 + 30, "Jantar": 21 * 60}
JANELA = 45
ATRAS_DIAS = 30


def tipo_da_hora(quando: str) -> str:
    h = int(quando[11:13]) + int(quando[14:16]) / 60
    return TIPOS[0] if 5 <= h < 11 else TIPOS[1] if 11 <= h < 15.5 else TIPOS[3] if 18.5 <= h else TIPOS[2]


def momento(texto: str | None) -> datetime:
    """A hora que ele escolheu ("2026-12-25T13:00"), ou agora. Nunca no futuro nem há mais de um mês."""
    agora = config.agora()
    if not texto:
        return agora
    try:
        q = datetime.fromisoformat(texto[:16]).replace(tzinfo=config.FUSO)
    except ValueError:
        raise ValueError("Essa data não se percebe.") from None
    if q > agora + timedelta(minutes=5) or q < agora - timedelta(days=ATRAS_DIAS):
        raise ValueError(f"A refeição tem de ser dos últimos {ATRAS_DIAS} dias.")
    return q


def resumo(c, refeicoes: list[dict]) -> dict:
    """Do que já está em JSON: dias com registo, seguidos, e o que costuma repetir."""
    hoje = config.hoje()
    por_dia: dict[str, int] = {}
    for r in c.execute("SELECT data,COUNT(*) AS n FROM refeicoes WHERE data>=? AND estado<>'agua' GROUP BY data", ((hoje - timedelta(days=120)).isoformat(),)):
        por_dia[r["data"]] = r["n"]
    # O dia de hoje ainda está a meio: não quebra a sequência.
    d, seguidos = hoje if por_dia.get(hoje.isoformat()) else hoje - timedelta(days=1), 0
    while por_dia.get(d.isoformat()):
        d, seguidos = d - timedelta(days=1), seguidos + 1
    costume: dict[str, dict] = {}
    for r in refeicoes:
        nome = (r.get("nome") or r.get("nota") or "").strip()
        if nome and r["estado"] == "pronta":
            x = costume.setdefault(nome.casefold(), {"id": r["id"], "nome": nome, "vezes": 0})
            x["vezes"] += 1
    return {"seguidos": seguidos, "semana": [{"data": (hoje - timedelta(days=i)).isoformat(), "n": por_dia.get((hoje - timedelta(days=i)).isoformat(), 0)}
                                            for i in range(6, -1, -1)],
            "costume": sorted(costume.values(), key=lambda x: -x["vezes"])[:6], "tipos": list(TIPOS)}


def lembrar(c, agora: datetime, enviar) -> int:
    p = db.ler(c, "prefs", {}) or {}
    if p.get("lembrar_refeicoes") is False or p.get("avisos") is False:
        return 0
    de, ate = p.get("silencio_de", 23), p.get("silencio_ate", 8)
    if (agora.hour >= de or agora.hour < ate) if de > ate else de <= agora.hour < ate:
        return 0
    m, ds, n = agora.hour * 60 + agora.minute, agora.date().isoformat(), 0
    for tipo, h in LEMBRAR.items():
        chave = "lembrete " + tipo
        if not h <= m < h + JANELA or c.execute("SELECT 1 FROM textos WHERE data=? AND tipo=?", (ds, chave)).fetchone():
            continue
        if any((r["tipo"] or tipo_da_hora(r["quando"])) == tipo for r in c.execute("SELECT tipo,quando FROM refeicoes WHERE data=? AND estado<>'agua'", (ds,))):
            continue
        if enviar(f"Senhor, ainda não registou o {tipo.lower()}. Uma fotografia chega: {config.URL}/#comida"):
            c.execute("INSERT OR REPLACE INTO textos VALUES(?,?,?,?)", (ds, chave, agora.isoformat(), "enviado"))
            n += 1
    return n
