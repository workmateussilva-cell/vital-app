"""«O que me faz bem e mal» e as experiências de 2 semanas. Só contas: coincidências que se repetem, não causas."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta

from . import analise, config, db, diario

MINIMO = 5  # noites de cada lado; com menos não se diz nada
PERIODO = 90
# chave -> (como se diz, unidade, diferença que já conta, mais é melhor)
MEDIDAS = {"sono": ("dormiu", "min", 20, True), "pulso_repouso": ("o pulso em repouso ficou", "bpm", 2, False),
           "variabilidade": ("a variabilidade do pulso ficou", "ms", 4, True)}
FATORES = {**diario.HABITOS, "treino": "Treinou"}
EXPERIENCIAS = {"deitar": "Deitar antes da meia-noite", "ecra": "Sem ecrã na cama", "cafe": "Sem café depois das 15h", "alcool": "Sem álcool"}
DIAS = 14


def _noite(c, dia: date) -> dict:
    """A noite que se segue ao dia: os dados da Google ficam na data em que se acorda."""
    d = dia + timedelta(days=1)
    s = analise.sono(c, d)
    v = {m: db.serie(c, m, d.isoformat(), d.isoformat()).get(d.isoformat()) for m in ("pulso_repouso", "variabilidade")}
    v["sono"] = s["total"] - (s.get("sestas") or 0) if s and s["total"] else None
    v["deitou"] = s["inicio"] if s and s["principal"] else None
    return v


def _media(v: list) -> float | None:
    v = [x for x in v if x is not None]
    return sum(v) / len(v) if v else None


def _quanto(medida: str, dif: float) -> str:
    _, unidade, _, _ = MEDIDAS[medida]
    if medida == "sono":
        m = round(abs(dif))
        return f"{'mais' if dif > 0 else 'menos'} {f'{m // 60}h{m % 60:02d}' if m >= 60 else f'{m} min'}"
    return f"{round(abs(dif))} {unidade} {'acima' if dif > 0 else 'abaixo'}"


def calcular(c, hoje: date | None = None) -> dict:
    hoje = hoje or config.hoje()
    desde = hoje - timedelta(days=PERIODO)
    respostas = diario.respostas(c, desde, hoje - timedelta(days=1))
    fora = analise.dias_doente(c, 0, 1)
    treinou = {r["data"] for r in c.execute("SELECT data FROM treinos WHERE data>=?", (desde.isoformat(),))}
    pulseira = c.execute("SELECT MIN(data) FROM dias WHERE metrica='pulso_repouso' AND valor IS NOT NULL").fetchone()[0]
    noites = {}

    def noite(ds: str) -> dict | None:
        if (date.fromisoformat(ds) + timedelta(days=1)).isoformat() in fora:
            return None
        if ds not in noites:
            noites[ds] = _noite(c, date.fromisoformat(ds))
        return noites[ds]

    padroes, a_juntar = [], []
    for chave, nome in FATORES.items():
        if chave == "treino":  # vem da pulseira: não se pergunta
            dias = [(hoje - timedelta(days=i)).isoformat() for i in range(1, PERIODO)]
            dias = [d for d in dias if pulseira and d >= pulseira]
            com, sem = [d for d in dias if d in treinou], [d for d in dias if d not in treinou]
        else:
            com = [d for d, itens in respostas.items() if chave in itens]
            sem = [d for d, itens in respostas.items() if chave not in itens]
        a, b = [n for n in map(noite, com) if n], [n for n in map(noite, sem) if n]
        for medida, (verbo, _, limiar, bom_se_mais) in MEDIDAS.items():
            x, y = [n[medida] for n in a if n[medida] is not None], [n[medida] for n in b if n[medida] is not None]
            if len(x) < MINIMO or len(y) < MINIMO:
                continue
            dif = _media(x) - _media(y)
            if abs(dif) >= limiar:
                quando = "Nos dias em que treinou" if chave == "treino" else f"Depois de «{nome.lower()}»"
                padroes.append({"fator": chave, "nome": nome, "bom": (dif > 0) == bom_se_mais, "com": len(x), "sem": len(y),
                                "forca": abs(dif) / limiar, "frase": f"{quando}, {verbo} {_quanto(medida, dif)}."})
        if chave != "treino" and com and (len(a) < MINIMO or len(b) < MINIMO):
            a_juntar.append({"nome": nome, "com": len(a), "sem": len(b)})
    padroes.sort(key=lambda p: -p["forca"])
    return {"dias": len(respostas), "minimo": MINIMO, "padroes": padroes, "a_juntar": a_juntar}


# ---------- experiências
def comecar(c, chave: str) -> None:
    if chave not in EXPERIENCIAS:
        raise ValueError("Escolha uma experiência.")
    if db.ler(c, "experiencia"):
        raise ValueError("Já há uma a decorrer. Termine-a primeiro.")
    if analise.doenca_ativa(c):
        raise ValueError("Comece quando estiver bom: doente, os números não dizem nada.")
    ini = diario.dia_corrente()
    fora = analise.dias_doente(c, 0, 1)
    antes = sum(_noite(c, d)["sono"] is not None for d in (ini - timedelta(days=i) for i in range(1, DIAS + 1))
                if (d + timedelta(days=1)).isoformat() not in fora)
    if antes < MINIMO:  # sem um «antes», no fim não haveria nada para comparar
        raise ValueError(f"Faltam {MINIMO - antes} noites normais antes de começar, para haver com que comparar.")
    db.guardar(c, "experiencia", {"chave": chave, "inicio": diario.dia_corrente().isoformat()})


def terminar(c) -> None:
    e = experiencia(c)
    if e and e["acabou"]:
        db.guardar(c, "experiencias_antigas", ([{k: e[k] for k in ("nome", "inicio", "cumpridos", "sabidos", "resultado")}]
                                               + db.ler(c, "experiencias_antigas", []))[:20])
    db.guardar(c, "experiencia", None)


def _cumpriu(chave: str, ds: str, itens: list | None, noite: dict) -> bool | None:
    if chave == "deitar":
        if not noite["deitou"]:
            return None
        h = datetime.fromisoformat(noite["deitou"]).hour
        return 18 <= h < 24
    return None if itens is None else chave not in itens


def experiencia(c, hoje: date | None = None) -> dict | None:
    e = db.ler(c, "experiencia")
    if not e:
        return None
    hoje, ini = hoje or diario.dia_corrente(), date.fromisoformat(e["inicio"])
    passados = max(0, min(DIAS, (hoje - ini).days))
    sabidos = cumpridos = 0
    for i in range(passados):
        d = ini + timedelta(days=i)
        ok = _cumpriu(e["chave"], d.isoformat(), diario.ler(c, d.isoformat()), _noite(c, d))
        sabidos += ok is not None
        cumpridos += bool(ok)
    fora = analise.dias_doente(c, 0, 1)

    def lado(dias):
        return [_noite(c, d) for d in dias if (d + timedelta(days=1)).isoformat() not in fora]

    antes = lado(ini - timedelta(days=i) for i in range(1, DIAS + 1))
    durante = lado(ini + timedelta(days=i) for i in range(passados))
    resultado = []
    for medida, (verbo, _, limiar, bom_se_mais) in MEDIDAS.items():
        x, y = [n[medida] for n in durante if n[medida] is not None], [n[medida] for n in antes if n[medida] is not None]
        if len(x) < MINIMO or len(y) < MINIMO:
            continue
        dif = _media(x) - _media(y)
        resultado.append({"frase": f"Durante a experiência, {verbo} {_quanto(medida, dif)}." if abs(dif) >= limiar
                          else f"{verbo.capitalize()} sem diferença que conte.", "bom": None if abs(dif) < limiar else (dif > 0) == bom_se_mais})
    return {"chave": e["chave"], "nome": EXPERIENCIAS[e["chave"]], "inicio": e["inicio"], "dia": min(DIAS, passados + 1), "dias": DIAS,
            "acabou": passados >= DIAS, "cumpridos": cumpridos, "sabidos": sabidos, "resultado": resultado}


def painel(c) -> dict:
    return {**calcular(c), "experiencia": experiencia(c), "antigas": db.ler(c, "experiencias_antigas", []), "opcoes": EXPERIENCIAS}


def para_equipa(c) -> dict:
    p = calcular(c)
    e = experiencia(c)
    return {"dias_de_diario": p["dias"], "o_que_se_repete": [f"{x['frase']} ({x['com']} noites contra {x['sem']})" for x in p["padroes"][:6]]
            or "ainda nada: faltam dias de diário", "experiencia": e and {k: e[k] for k in ("nome", "dia", "cumpridos", "sabidos")}}
