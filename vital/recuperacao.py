"""A recuperação, de 0 a 100: como o corpo acordou em comparação com o normal da própria pessoa.

Inspirada no que a WHOOP e a Oura publicam (variabilidade do pulso a pesar mais, depois pulso em repouso e sono,
depois respiração). Os pesos são nossos: nenhuma das duas revela os seus. Só contas, nenhum modelo.
"""
from __future__ import annotations

from datetime import date, timedelta

from . import analise, db

MIN_NOITES = 4                      # antes disto não há percentagem; até 7 noites é provisória
PESOS = {"variabilidade": .5, "sono": .25, "pulso_repouso": .2, "respiracao": .05}
OBRIGATORIOS = ("variabilidade", "pulso_repouso")
SO_DESCONTAM = ("temperatura", "oxigenio")
PALAVRAS = {"cima": "Em cima", "meio": "A meio", "baixo": "Em baixo"}
CONSELHO = {"cima": "Bom dia para puxar por si.", "meio": "Dia normal: não exagere.", "baixo": "Poupe-se hoje e deite-se cedo."}


def faixa(valor: int) -> str:
    return "cima" if valor >= 67 else "meio" if valor >= 34 else "baixo"


def _entre(x: float) -> float:
    return max(0.0, min(100.0, x))


def _efeito(pontos: float, ajuda: int = 65, prejudica: int = 40) -> str:
    return "ajuda" if pontos >= ajuda else "prejudica" if pontos < prejudica else "igual"


def fatores(c, dia: date, meta_min: float) -> list[dict]:
    """O que entra na conta nessa noite, com o valor, o normal e se ajudou ou prejudicou."""
    saida = []
    for m, (nome, unidade, casas, _, mau) in analise.SINAIS.items():
        v = analise.serie(c, m, dia, dia).get(dia.isoformat())
        n = analise.normal(c, m, dia, minimo=MIN_NOITES)
        f = {"id": m, "nome": nome, "unidade": unidade, "casas": casas, "valor": v, "noites": n["noites"],
             "normal": n.get("centro"), "pontos": None, "efeito": None, "desconto": 0}
        if v is not None and n["pronto"]:
            if m in SO_DESCONTAM:
                fora = analise._alterado(m, v, n)
                f["efeito"], f["desconto"] = ("prejudica", 10) if fora else ("igual", 0)
            else:  # 50 é um dia igual ao normal dele: o verde fica para noites melhores do que o costume
                f["pontos"] = round(_entre(50 - mau * 20 * (v - n["centro"]) / n["desvio"]))
                f["efeito"] = _efeito(f["pontos"])
        saida.append(f)
    s = analise.sono(c, dia)
    total = s["total"] if s else None
    pontos = round(_entre((total / meta_min - .5) * 200)) if total else None
    saida.insert(2, {"id": "sono", "nome": "Sono", "unidade": "min", "casas": 0, "valor": total, "noites": None,
                     "normal": meta_min, "pontos": pontos, "efeito": None if pontos is None else _efeito(pontos, 80, 55), "desconto": 0})
    return saida


def pontuar(fs: list[dict]) -> int | None:
    com = {f["id"]: f["pontos"] for f in fs if f["pontos"] is not None}
    if any(m not in com for m in OBRIGATORIOS):
        return None
    peso = sum(PESOS[m] for m in com)
    return round(_entre(sum(PESOS[m] * p for m, p in com.items()) / peso - sum(f["desconto"] for f in fs)))


def noites_medidas(fs: list[dict]) -> int:
    return min(f["noites"] for f in fs if f["id"] in OBRIGATORIOS)


def hoje(c, e: dict, meta_min: float) -> dict:
    """A recuperação desta noite. Nunca fica acima do que a frase do estado do corpo permite."""
    base = {"valor": None, "faixa": None, "palavra": None, "provisoria": False, "dia": e["dia"], "noites": 0,
            "noites_precisas": MIN_NOITES, "fatores": []}
    fs = fatores(c, date.fromisoformat(e["dia"]), meta_min) if e["dia"] else []
    base.update(fatores=fs, noites=noites_medidas(fs) if fs else 0)
    if e["nivel"] == "doente":
        return {**base, "estado": "doente", "faixa": "baixo", "palavra": PALAVRAS["baixo"],
                "frase": f"Está no {e['doente']['dia']}.º dia de doença. A percentagem aparece cerca de uma semana depois de ficar bom: são precisas {MIN_NOITES} noites normais."}
    if not e["dia"]:
        return {**base, "estado": "sem_dados", "palavra": "Sem dados", "frase": "A pulseira ainda não enviou esta noite."}
    valor = pontuar(fs)
    if valor is None:
        if base["noites"] < MIN_NOITES:
            return {**base, "estado": "aprender", "palavra": "A calibrar",
                    "frase": f"{base['noites']} de {MIN_NOITES} noites sem doença. Depois disso aparece a percentagem."}
        return {**base, "estado": "sem_dados", "palavra": "Sem dados",
                "frase": "Esta noite faltou o pulso em repouso ou a variabilidade."}
    teto = {"alerta": 33, "calma": 66, "melhorar": 66}.get(e["nivel"], 100)
    if (e["carga"].get("razao") or 0) > 1.5:
        valor = max(0, valor - 10)
    valor = min(teto, valor)
    f = faixa(valor)
    provisoria = base["noites"] < analise.MIN_NOITES   # ainda sem avisos de doença: não se manda puxar
    return {**base, "estado": "pronta", "valor": valor, "faixa": f, "palavra": PALAVRAS[f],
            "frase": "Valor provisório: guie-se por como se sente." if provisoria else CONSELHO[f], "provisoria": provisoria}


def historico(c, ate: date, meta_min: float, agora: dict | None = None, dias: int = 14) -> list[dict]:
    """Os últimos dias, para o gráfico. Dias de doença ficam sem número; o do anel é o mesmo número do anel."""
    doente = analise.dias_doente(c, 0, 0)
    saida = []
    for i in range(dias - 1, -1, -1):
        d = ate - timedelta(days=i)
        valor = None
        if d.isoformat() not in doente:
            fs = fatores(c, d, meta_min)
            valor = pontuar(fs)
            if valor is not None:
                alterados = sum(analise._alterado(s["id"], s["valor"], s["normal"]) for s in analise.sinais(c, d) if s["valor"] is not None)
                curta = any(f["id"] == "sono" and f["valor"] and f["valor"] < 360 for f in fs)
                valor = min(33 if alterados >= 2 else 66 if alterados or curta else 100, valor)
        ficou_doente = d.isoformat() in doente
        if agora and agora["valor"] is not None and agora["dia"] == d.isoformat():
            valor, ficou_doente = agora["valor"], False
        saida.append({"data": d.isoformat(), "valor": valor, "doente": ficou_doente})
    return saida


def meta_sono(c) -> float:
    return 60 * float(db.ler(c, "prefs", {}).get("meta_sono") or 8)
