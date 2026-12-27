"""Acompanhar uma doença e a recuperação: pergunta diária, plano do dia, histórico e o que a costuma trazer.

Tudo são regras fixas. Os textos seguem o SNS 24: não há diagnósticos, doses nem remédios receitados pela app.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta

from . import agentes, analise, config, db, plano

COMO = {"bem": "bem", "assim": "mais ou menos", "melhor": "melhor", "igual": "igual", "pior": "pior"}
CAUSAS = {"frio": "Frio", "alcool": "Álcool", "noitadas": "Noitadas", "viagem": "Viagem", "stress": "Stress", "contacto": "Estive com doentes"}
ANTIBIOTICO = {"nao": "Não", "receitado": "Sim, receitado pelo médico", "sobra": "Sim, um que tinha em casa"}
# regresso.md: dois dias muito leves, dois a meio gás, depois o normal
REGRESSO = ["Caminhada ou esforço muito fácil, 15 a 30 minutos", "Caminhada ou esforço muito fácil, 15 a 30 minutos",
            "Cerca de metade do treino habitual", "Cerca de metade do treino habitual"]
SNS = "Ligue para o SNS 24 (808 24 24 24) ou fale com o seu médico."


def _checkin(c, dia: str) -> dict | None:
    r = c.execute("SELECT dados FROM checkin WHERE data=?", (dia,)).fetchone()
    return json.loads(r["dados"]) if r else None


def _juntar(c, dia: str, novo: dict) -> dict:
    d = (_checkin(c, dia) or {}) | {k: v for k, v in novo.items() if v not in (None, "")}
    c.execute("INSERT OR REPLACE INTO checkin VALUES(?,?,?)", (dia, config.agora().isoformat(), json.dumps(d, ensure_ascii=False)))
    return d


def _causas(dia: dict) -> set[str]:
    """O que houve nesse dia, venha da pergunta da doença ou do diário."""
    return set(dia.get("causas", [])) | (set(dia.get("diario", [])) & set(CAUSAS))


def registar(c, p: dict) -> dict:
    """A resposta de hoje. Sintomas e febre vão para a tabela de sintomas, que já alimenta os avisos."""
    como = p.get("como")
    if como not in COMO:
        raise ValueError("Diga como se sente.")
    antibiotico = p.get("antibiotico") or None
    if antibiotico and antibiotico not in ANTIBIOTICO:
        raise ValueError("Resposta desconhecida sobre o antibiótico.")
    causas = [x for x in p.get("causas", []) if x in CAUSAS]
    intensidade = p.get("intensidade") if p.get("intensidade") in ("leve", "moderado", "forte") else None
    novo = {"como": como, "causas": causas if "causas" in p else None, "antibiotico": antibiotico, "intensidade": intensidade,
            "medicacao": str(p.get("medicacao", "")).strip()[:200]}
    if "outro" in p:  # pode apagar o que tinha escrito
        novo["outro"] = str(p["outro"]).strip()[:300] or " "
    if "sintomas" in p:
        novo["sintomas"] = [x for x in p["sintomas"] if x in analise.SINTOMAS or x in analise.URGENTES]
    return _juntar(c, config.hoje().isoformat(), novo)


def acordei(c, hora: str) -> None:
    """A hora a que acordou hoje, escrita por ele: manda sobre a da pulseira."""
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", hora or ""):
        raise ValueError("Diga a hora a que acordou.")
    _juntar(c, config.hoje().isoformat(), {"acordou": hora})


def _antes(c, desde: str) -> dict:
    """O que disse por último nesta doença, para o formulário já vir preenchido."""
    saida = {"sentia": [], "sentia_outro": "", "antibiotico_dito": False}
    for x in c.execute("SELECT dados FROM checkin WHERE data>=? ORDER BY data", (desde,)):
        d = json.loads(x["dados"])
        if "sintomas" in d:
            saida["sentia"] = [s for s in d["sintomas"] if s in analise.SINTOMAS]
        if "outro" in d:
            saida["sentia_outro"] = d["outro"].strip()
        saida["antibiotico_dito"] = saida["antibiotico_dito"] or bool(d.get("antibiotico"))
    return saida


def _alarmes(c) -> list[str]:
    """Sinais de alarme marcados há pouco, para voltar a perguntar por eles. O que respondeu hoje manda."""
    hoje = config.hoje()
    r = _checkin(c, hoje.isoformat())
    if r and "sintomas" in r:
        marcados = set(r["sintomas"])
    else:
        desde = (hoje - timedelta(days=2)).isoformat()
        marcados = {s for x in c.execute("SELECT dados FROM checkin WHERE data>=?", (desde,)) for s in json.loads(x["dados"]).get("sintomas", [])}
        marcados |= {s for x in c.execute("SELECT lista FROM sintomas WHERE data>=?", (desde,)) for s in json.loads(x["lista"])}
    return [k for k in analise.URGENTES if k in marcados]


def causas(c, lista: list) -> None:
    """Só o que houve (saída, álcool, frio), sem mexer em como se sente. Junta-se ao que já marcou hoje."""
    ds = config.hoje().isoformat()
    novas = set((_checkin(c, ds) or {}).get("causas", [])) | {x for x in lista if x in CAUSAS}
    if not novas:
        raise ValueError("Escolha o que houve.")
    _juntar(c, ds, {"causas": sorted(novas)})


def feito(c, item: str, sim: bool) -> None:
    if re.fullmatch(r"r-\d+-\d\d:\d\d", item):
        return plano.tomar(c, item, sim)
    if not re.fullmatch(r"p-\d+-\d+|regresso", item):
        raise ValueError("Passo desconhecido.")
    ds = config.hoje().isoformat()
    ja = set((_checkin(c, ds) or {}).get("feito", []))
    ja = ja | {item} if sim else ja - {item}
    _juntar(c, ds, {"feito": sorted(ja)})


def episodios(c) -> list[dict]:
    hoje = config.hoje()
    saida = []
    for r in c.execute("SELECT * FROM doenca ORDER BY inicio DESC LIMIT 20"):
        ini = date.fromisoformat(r["inicio"])
        fim = date.fromisoformat(r["fim"]) if r["fim"] else hoje
        causas = set()
        for x in c.execute("SELECT dados FROM checkin WHERE data>=? AND data<=?", ((ini - timedelta(days=3)).isoformat(), fim.isoformat())):
            causas |= _causas(json.loads(x["dados"]))
        saida.append({"inicio": r["inicio"], "fim": r["fim"], "dias": (fim - ini).days + 1, "causas": [CAUSAS[k] for k in CAUSAS if k in causas]})
    return saida


def estado(c) -> dict:
    """O que se sabe dele agora: a resposta mais recente desta doença."""
    ativa = analise.doenca_ativa(c)
    junto: dict = {"dia": ativa["dia"] if ativa else None}
    desde = ativa["inicio"] if ativa else config.hoje().isoformat()
    for x in c.execute("SELECT data,dados FROM checkin WHERE data>=? ORDER BY data", (desde,)):
        d = json.loads(x["dados"])
        junto.update({k: d[k] for k in ("sintomas", "outro", "intensidade") if k in d})
    if "sintomas" not in junto:  # registos feitos antes de os sintomas irem também na pergunta do dia
        u = c.execute("SELECT lista FROM sintomas WHERE data>=? ORDER BY id DESC LIMIT 1", (desde,)).fetchone()
        junto["sintomas"] = json.loads(u["lista"]) if u else []
    r = c.execute("SELECT MAX(febre) f FROM sintomas WHERE data=?", (config.hoje().isoformat(),)).fetchone()
    junto["febre"] = r["f"]
    junto["outro"] = junto.get("outro", "").strip()
    junto["sintomas"] = [{**analise.SINTOMAS, **analise.URGENTES}.get(s, s) for s in junto.get("sintomas", [])]
    return junto


def painel(c) -> dict:
    hoje = config.hoje()
    ativa = analise.doenca_ativa(c)
    fase, dia_regresso = None, None
    if ativa:
        fase = "doente"
    else:
        r = c.execute("SELECT fim FROM doenca WHERE fim IS NOT NULL ORDER BY fim DESC LIMIT 1").fetchone()
        if r:
            n = (hoje - date.fromisoformat(r["fim"])).days
            if 1 <= n <= len(REGRESSO):
                fase, dia_regresso = "regresso", n
    resposta = _checkin(c, hoje.isoformat())
    ja = set((resposta or {}).get("feito", []))
    agora = plano.dia(c, estado(c), ja) if fase == "doente" else None
    itens = agora["itens"] if agora else [{"id": "regresso", "hora": "", "tipo": "cuidar", "texto": REGRESSO[dia_regresso - 1],
                                           "detalhe": "", "feito": "regresso" in ja}] if fase == "regresso" else []
    desde = (date.fromisoformat(ativa["inicio"]) if ativa else hoje - timedelta(days=13)).isoformat()
    febres = {x["data"]: x["f"] for x in c.execute("SELECT data,MAX(febre) f FROM sintomas WHERE data>=? GROUP BY data", (desde,))}
    respostas = {x["data"]: json.loads(x["dados"]) for x in c.execute("SELECT data,dados FROM checkin WHERE data>=? ORDER BY data", (desde,))}
    marcados: dict[str, list] = {}
    for x in c.execute("SELECT data,lista FROM sintomas WHERE data>=?", (desde,)):
        marcados.setdefault(x["data"], []).extend(json.loads(x["lista"]))
    nomes = {**analise.SINTOMAS, **analise.URGENTES}
    a0, fonte = plano.acordar(c)
    return {**_antes(c, ativa["inicio"] if ativa else hoje.isoformat()), "acordou": plano._hhmm(a0), "acordou_por": fonte, "alarmes": _alarmes(c),
            "fase": fase, "ativa": ativa, "dia_regresso": dia_regresso, "respondeu": bool(resposta and resposta.get("como")), "hoje": resposta or {},
            "plano": itens, "dia_plano": agora, "remedios": plano.remedios(c),
            "evolucao": [{"data": d, "como": COMO.get((respostas.get(d) or {}).get("como")), "febre": febres.get(d),
                          "sintomas": [nomes.get(x, x) for x in dict.fromkeys((respostas.get(d) or {}).get("sintomas") or marcados.get(d, []))],
                          "outro": (respostas.get(d) or {}).get("outro", "").strip(), "intensidade": (respostas.get(d) or {}).get("intensidade"),
                          "antibiotico": ANTIBIOTICO.get((respostas.get(d) or {}).get("antibiotico")), "medicacao": (respostas.get(d) or {}).get("medicacao")}
                         for d in sorted(set(febres) | set(respostas))],
            "episodios": episodios(c), "causas": CAUSAS, "antibiotico": ANTIBIOTICO}


def avisos(c, dia: date) -> list[dict]:
    a = []
    ds = dia.isoformat()
    aviso = analise._aviso
    respostas = {x["data"]: json.loads(x["dados"]) for x in c.execute(
        "SELECT data,dados FROM checkin WHERE data>? AND data<=?", ((dia - timedelta(days=5)).isoformat(), ds))}
    hoje = respostas.get(ds, {})
    ativa = analise.doenca_ativa(c)
    if ativa and hoje.get("como") == "pior" and any(v.get("como") == "melhor" for k, v in respostas.items() if k < ds):
        a.append(aviso(f"recaida-{ds}", "medico", "Piorou depois de ter melhorado", SNS + " " + analise.QUANDO_112, "Foi o que respondeu nestes dias."))
    if hoje.get("antibiotico") == "sobra":
        a.append(aviso(f"antibiotico-{ds}", "medico", "Antibiótico sem receita",
                       "Os antibióticos não tratam gripes nem constipações, e tomados sem indicação deixam de funcionar quando são precisos. "
                       "Fale hoje com o médico ou o farmacêutico antes de continuar.", "Indicou que está a tomar um que tinha em casa."))
    outro = (hoje.get("outro") or "").strip()
    if outro and (fixa := agentes.urgencia(outro)):
        a.append(aviso(f"outro-{ds}", "urgente", "Ligue 112", fixa, f"Escreveu: {outro[:80]}"))
    dor = "dor_peito" in hoje.get("sintomas", []) or bool(c.execute("SELECT 1 FROM sintomas WHERE data=? AND lista LIKE '%dor_peito%'", (ds,)).fetchone())
    for chave, nivel, titulo, texto, porque in plano.misturas(c, dor):
        a.append(aviso(f"{chave}-{ds}", nivel, titulo, texto, porque))
    ano = (dia - timedelta(days=365)).isoformat()
    vezes = c.execute("SELECT COUNT(*) n FROM doenca WHERE inicio>=?", (ano,)).fetchone()["n"]
    if vezes >= 3:
        a.append(aviso(f"repetido-{dia.year}-{vezes}", "atencao", "Tem ficado doente muitas vezes",
                       "Vale a pena falar disto numa consulta e levar o histórico do Vital.", f"{vezes} vezes nos últimos 12 meses."))
    # Noites curtas, álcool e frio acumulados em três dias baixam as defesas.
    peso = sum(len({"alcool", "noitadas", "frio"} & _causas(v)) for k, v in respostas.items() if k >= (dia - timedelta(days=2)).isoformat())
    if not ativa and peso >= 3:
        a.append(aviso(f"prevenir-{ds}", "atencao", "Cuidado para não adoecer",
                       "Hoje deite-se cedo, sem álcool, beba água e agasalhe-se.", "Álcool, noitadas ou frio nos últimos três dias."))
    return a


def lembrar(c, hora: int) -> None:
    """Enquanto está doente, pergunta uma vez por dia como está."""
    ds = config.hoje().isoformat()
    # A notificação da manhã já pergunta: de manhã não se repete.
    if hora < 15 and c.execute("SELECT 1 FROM textos WHERE tipo='manha' AND data=?", (ds,)).fetchone():
        return
    # Antes das 13h só se pergunta a quem já acordou.
    if hora < 13:
        a0, fonte = plano.acordar(c)
        agora = config.agora()
        if fonte == "costume" or agora.hour * 60 + agora.minute < a0 + 20:
            return
    if 10 <= hora < 21 and analise.doenca_ativa(c) and not (_checkin(c, ds) or {}).get("como"):
        c.execute("INSERT OR IGNORE INTO avisos(chave,data,quando,nivel,titulo,texto,porque) VALUES(?,?,?,'atencao',?,?,'')",
                  (f"checkin-{ds}", ds, config.agora().isoformat(), "Como está hoje?",
                   f"Responda em {config.URL}: ajuda a ver se está a melhorar."))
