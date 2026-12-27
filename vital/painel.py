"""Dados detalhados para os ecrãs: a noite ao pormenor, as tendências e a tabela de tudo."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from . import analise, config, db

METAS = {"sono": 480, "passos": 8000, "esforco": 150}          # esforço: minutos por semana
DIARIAS = ("passos", "km", "kcal", "kcal_ativas", "ativo", "sedentario", "pisos", "esforco", "pulso_repouso", "variabilidade", "respiracao", "temperatura", "oxigenio", "peso")


def _t(iso: str) -> datetime:
    return datetime.fromisoformat(iso)


def pulso(c, de: datetime, ate: datetime) -> list[list]:
    """Pulso de 5 em 5 minutos entre dois instantes: [hora, mínimo, média, máximo]."""
    margem = (de - timedelta(days=1)).date().isoformat()
    saida = [[r["hora"], r["minimo"], r["media"], r["maximo"]] for r in c.execute(
        "SELECT * FROM pulso_fino WHERE hora>=? ORDER BY hora", (margem,)) if de <= _t(r["hora"]) <= ate and r["media"] is not None]
    return sorted(saida, key=lambda x: _t(x[0]))


def _resumo_noite(s: dict) -> dict:
    cama = s.get("periodo") or (_t(s["fim"]) - _t(s["inicio"])).total_seconds() / 60
    dormido = s.get("minutos")
    return {k: s.get(k) for k in ("data", "inicio", "fim", "total", "profundo", "rem", "leve", "acordado", "sestas")} | {
        "na_cama": round(cama), "eficiencia": min(100, round(dormido / cama * 100)) if dormido and cama else None}


def noites(c, dias: int = 90) -> list[dict]:
    d = config.hoje()
    saida = []
    for i in range(dias):
        s = analise.sono(c, d - timedelta(days=i))
        if s:
            saida.append(_resumo_noite(s))
    return saida


def noite(c, dia: str | None) -> dict:
    todas = noites(c)
    if not todas:
        return {"noite": None, "noites": []}
    data = dia if any(n["data"] == dia for n in todas) else todas[0]["data"]
    s = analise.sono(c, date.fromisoformat(data))
    ini, fim, fases = _t(s["inicio"]), _t(s["fim"]), s.get("fases", [])
    acordares = [f for i, f in enumerate(fases) if f[0] in ("AWAKE", "RESTLESS") and 0 < i < len(fases) - 1]
    fundo = next((f for f in fases if f[0] == "DEEP"), None)
    p = pulso(c, ini, fim)
    medias = [x[2] for x in p]
    def finos(tipo):  # as horas guardam fuso diferente: compara-se o instante
        perto = c.execute("SELECT hora,valor FROM amostras WHERE tipo=? AND hora>=? AND hora<? ORDER BY hora", (
            tipo, (ini - timedelta(days=1)).date().isoformat(), (fim + timedelta(days=2)).date().isoformat()))
        return [[r["hora"], r["valor"]] for r in perto if ini <= _t(r["hora"]) <= fim + timedelta(hours=1)]
    respiracao = {k: round(v[-1][1], 1) for k, v in ((k, finos("resp_" + k)) for k in ("fundo", "leve", "sonhos")) if v}
    return {"noite": _resumo_noite(s) | {
        "fases": fases, "despertares": len(acordares),
        "vfc": finos("vfc"), "spo2": finos("spo2"), "respiracao_fases": respiracao,
        "ate_profundo": round((_t(fundo[1]) - ini).total_seconds() / 60) if fundo else None,
        "pulso": p, "pulso_min": round(min(x[1] or x[2] for x in p)) if p else None,
        "pulso_medio": round(sum(medias) / len(medias)) if medias else None,
        "sinais": [{k: x[k] for k in ("id", "nome", "unidade", "casas", "valor", "alterado", "normal")}
                   for x in analise.sinais(c, date.fromisoformat(data))]}, "noites": todas}


def tabela(c, dias: int) -> dict:
    """Uma linha por dia com tudo o que há. Dias sem nada não aparecem."""
    d = config.hoje()
    ini = d - timedelta(days=dias - 1)
    series = {m: analise.serie(c, m, ini, d) for m in DIARIAS}
    linhas = []
    for i in range(dias):
        x = d - timedelta(days=i)
        ds = x.isoformat()
        linha = {m: series[m].get(ds) for m in DIARIAS}
        s = analise.sono(c, x)
        linha |= {"sono": s and s["total"], "profundo": s and s["profundo"], "rem": s and s["rem"]}
        if any(v is not None for v in linha.values()):
            linhas.append({"data": ds} | linha)
    normais = {m: analise.normal(c, m, d) for m in analise.SINAIS}
    return {"inicio": ini.isoformat(), "fim": d.isoformat(), "linhas": linhas, "normais": normais,
            "doente": sorted(x for x in analise.dias_doente(c, 0, 0) if ini.isoformat() <= x <= d.isoformat())}


def _metas(c) -> dict:
    p = db.ler(c, "prefs", {}) or {}
    return {**METAS, **({"passos": p["meta_passos"]} if p.get("meta_passos") else {}), **({"sono": p["meta_sono"] * 60} if p.get("meta_sono") else {})}


def painel(c) -> dict:
    """O que o ecrã Hoje desenha: 14 dias de cada valor, o pulso das últimas 24 horas e os anéis."""
    agora = config.agora()
    t = tabela(c, 14)
    hoje = config.hoje()
    esforco = db.serie(c, "esforco", (hoje - timedelta(days=6)).isoformat(), hoje.isoformat())
    return {"dias": t["linhas"], "inicio": t["inicio"], "fim": t["fim"], "normais": t["normais"], "metas": _metas(c),
            "esforco7": round(sum(esforco.values())), "pulso": pulso(c, agora - timedelta(hours=24), agora)}
