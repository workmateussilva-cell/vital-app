"""O dia de quem está doente, com horas: o que comer e beber, quando medir, e os remédios que a pessoa indicou.

A app nunca escolhe remédios nem doses: a pessoa escreve o que o folheto ou o médico mandam, a app lembra.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timedelta

from . import agentes, config, db, diario, rotina

TIPOS = ("comer", "beber", "medir", "descansar", "cuidar")
# (minutos depois de acordar, tipo, texto, detalhe): o plano que vale quando o Claude não responde
FIXO = [(0, "medir", "Medir a temperatura", "Registe o valor em «Como estou»."),
        (20, "comer", "Pequeno-almoço leve", "Iogurte, fruta e pão ou papas de aveia."),
        (60, "beber", "Um copo grande de água", ""),
        (180, "beber", "Chá morno e uma peça de fruta", "Mel e limão podem aliviar a garganta."),
        (270, "comer", "Sopa e prato simples", "Canja ou sopa de legumes, arroz, frango ou peixe."),
        (360, "descansar", "Descansar deitado", "Uma sesta curta ajuda."),
        (480, "comer", "Lanche", "Fruta, iogurte ou torradas."),
        (600, "medir", "Medir a temperatura", ""),
        (630, "comer", "Jantar leve", "Sopa e qualquer coisa fácil de digerir."),
        (720, "cuidar", "Arejar o quarto e lavar o nariz com soro", ""),
        (810, "descansar", "Deitar", "Telemóvel longe da cama.")]
ESQUEMA = {"type": "object", "required": ["resumo", "evitar", "itens"], "properties": {
    "resumo": {"type": "string"}, "evitar": {"type": "array", "items": {"type": "string"}},
    "itens": {"type": "array", "items": {"type": "object", "required": ["depois_de_acordar_min", "tipo", "texto", "detalhe"], "properties": {
        "depois_de_acordar_min": {"type": "integer"}, "tipo": {"type": "string", "enum": list(TIPOS)},
        "texto": {"type": "string"}, "detalhe": {"type": "string"}}}}}}

# Só para avisar de misturas. Nomes comuns em Portugal.
PARACETAMOL = r"ben.?u.?ron|benuron|benerum|paracetamol|panadol|antigripp|c[eê]gripe|ilvico|griponal"
ANTIHISTAMINICO = r"bilaxten|bilastina|cetirizina|zyrtec|loratadina|claritine|desloratadina|aerius|ebastina|kestine|fexofenadina|telfast|actifed|c[eê]gripe|ilvico|griponal|antigripp"
DESCONGESTIONANTE = r"actifed|sudafed|pseudoefedrina|fenilefrina|cegrinaso"
ANTIBIOTICO = r"amoxicilina|clavamox|augmentin|azitromicina|zithromax|claritromicina|cefuroxima|antibi[oó]tico|ciprofloxacina|levofloxacina"


def _minutos(hhmm: str) -> int:
    return int(hhmm[:2]) * 60 + int(hhmm[3:])


def _hhmm(m: int) -> str:
    m = max(0, min(m, 23 * 60 + 59))
    return f"{m // 60:02d}:{m % 60:02d}"


def _fim(r) -> int:
    t = datetime.fromisoformat(r["fim"].replace("Z", "+00:00")).astimezone(config.agora().tzinfo)
    return t.hour * 60 + t.minute


def acordar(c) -> tuple[int, str]:
    """A que horas acordou HOJE, em minutos, e de onde se sabe. A hora habitual só serve enquanto não há a de hoje."""
    ds = config.hoje().isoformat()
    r = c.execute("SELECT dados FROM checkin WHERE data=?", (ds,)).fetchone()
    dito = json.loads(r["dados"]).get("acordou") if r else None
    if dito:
        return _minutos(dito), "disse"
    r = c.execute("SELECT fim FROM sonos WHERE principal=1 AND data=? ORDER BY fim DESC LIMIT 1", (ds,)).fetchone()
    if r and 3 * 60 <= _fim(r) <= 16 * 60:
        return _fim(r), "pulseira"
    hora = (db.ler(c, "perfil", {}) or {}).get("acordar")
    if hora and re.fullmatch(r"\d\d:\d\d", hora):
        return _minutos(hora), "costume"
    r = c.execute("SELECT fim FROM sonos WHERE principal=1 ORDER BY data DESC LIMIT 1").fetchone()
    if r:
        return max(6 * 60, min(_fim(r), 11 * 60)), "costume"
    return 9 * 60, "costume"


def deitar(c) -> int:
    """A hora de deitar que a app já recomenda; sem ela, 23h30."""
    h = rotina.hora_deitar(c, config.hoje())
    if not h:
        return 23 * 60 + 30
    m = _minutos(h["deitar"])
    return min(m + 1440 if m < 720 else m, 23 * 60 + 59)


def _e_deitar(x: dict) -> bool:
    # «Deitar-se meia hora» é uma sesta, não o fim do dia.
    return bool(re.fullmatch(r"(deitar|ir para a cama|ir dormir|dormir|go to bed|bed ?time)( cedo| para dormir| e dormir)?\.?", x["texto"].strip(), re.I))


def remedios(c) -> list[dict]:
    hoje = config.hoje().isoformat()
    return [{**dict(r), "horas": json.loads(r["horas"])} for r in
            c.execute("SELECT * FROM remedios WHERE ativo=1 AND (ate='' OR ate>=?) ORDER BY id", (hoje,))]


def guardar_remedio(c, p: dict) -> None:
    nome = str(p.get("nome", "")).strip()[:80]
    if not nome:
        raise ValueError("Escreva o nome do remédio.")
    horas = sorted({h for h in p.get("horas", []) if isinstance(h, str) and re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", h)})[:8]
    if not horas:
        raise ValueError("Indique pelo menos uma hora.")
    ate = str(p.get("ate", ""))
    c.execute("INSERT INTO remedios(nome,dose,horas,ate,ativo) VALUES(?,?,?,?,1)",
              (nome, str(p.get("dose", "")).strip()[:80], json.dumps(horas), ate if re.fullmatch(r"\d{4}-\d\d-\d\d", ate) else ""))


def nomes(c) -> list[str]:
    """Tudo o que disse que está a tomar: os da lista e os que escreveu à mão nos últimos três dias."""
    todos = [r["nome"] for r in remedios(c)]
    for x in c.execute("SELECT dados FROM checkin WHERE data>=?", ((config.hoje() - timedelta(days=2)).isoformat(),)):
        todos += re.split(r"[,;+\n]| e ", json.loads(x["dados"]).get("medicacao", ""))
    vistos = {}
    for n in todos:
        if n.strip():
            vistos.setdefault(re.sub(r"[^a-zà-ú]", "", n.lower()), n.strip())
    return list(vistos.values())


def misturas(c, dor_peito: bool) -> list[dict]:
    tudo = nomes(c)
    com = lambda padrao: [n for n in tudo if re.search(padrao, n.lower())]
    a = []
    if len(p := com(PARACETAMOL)) >= 2:
        a.append(("paracetamol", "medico", "Pode estar a tomar paracetamol duas vezes",
                  "Não tome os dois sem falar com um farmacêutico: paracetamol a mais faz mal ao fígado.", ", ".join(p)))
    if len(h := com(ANTIHISTAMINICO)) >= 2:
        a.append(("antihistaminico", "atencao", "Dois anti-histamínicos ao mesmo tempo",
                  "Podem dar muito sono e boca seca. Pergunte na farmácia se precisa dos dois.", ", ".join(h)))
    if d := com(DESCONGESTIONANTE):
        a.append(("descongestionante", "medico" if dor_peito else "atencao", "Cuidado com o descongestionante",
                  "Pode acelerar o coração e subir a tensão. " + ("Como marcou dor no peito, não tome mais sem um médico ou o SNS 24 (808 24 24 24) dizerem que pode."
                  if dor_peito else "Confirme na farmácia, sobretudo se sentir palpitações, e evite álcool."), ", ".join(d)))
    return a


def _perfil_texto(c, estado: dict) -> str:
    perfil = db.ler(c, "perfil", {}) or {}
    return json.dumps({"sintomas": estado.get("sintomas", []), "outro": estado.get("outro", ""), "intensidade": estado.get("intensidade", ""),
                       "febre": estado.get("febre"), "dia_de_doenca": estado.get("dia"),
                       **{k: perfil.get(k) for k in ("alergias", "condicoes", "comidas", "peso", "objetivos") if perfil.get(k)}},
                      ensure_ascii=False)


def assinatura(c, estado: dict) -> str:
    return hashlib.sha1(_perfil_texto(c, {**estado, "dia": None}).encode()).hexdigest()[:10]


def gerar(c, estado: dict, lingua: str) -> None:
    """Plano feito à medida, só do que falta do dia. Sem remédios: esses só entram pela mão da pessoa."""
    a0, _ = acordar(c)
    agora = config.agora().hour * 60 + config.agora().minute
    fim = max(deitar(c), a0 + 60)
    desde, ate = max(0, agora - a0), max(0, fim - 15 - a0)
    restam = fim - max(agora, a0)
    quantos = "Entre 8 e 12" if restam >= 600 else "Entre 5 e 8" if restam >= 300 else "Entre 2 e 4"
    comeu = [r["tipo"] or diario.tipo_da_hora(r["quando"]) for r in c.execute(
        "SELECT tipo,quando FROM refeicoes WHERE data=? AND estado<>'agua'", (config.hoje().isoformat(),))]
    texto = (f"Faz o resto do plano de hoje para esta pessoa, que está doente em casa. Acordou às {_hhmm(a0)}, agora são {_hhmm(agora)} "
             f"e deita-se às {_hhmm(fim)}. Só momentos de agora até deitar: `depois_de_acordar_min` entre {desde} e {ate}, e o último é "
             f"«Deitar». Refeições já feitas hoje: {', '.join(comeu) or 'nenhuma registada'}; não as repitas. {quantos} momentos, com refeições concretas "
             "(o prato, não «comer bem»), líquidos, medir a temperatura, descanso e cuidados simples para os sintomas que tem. Respeita alergias e o que "
             "não come. NÃO incluas medicamentos, suplementos nem doses. `resumo`: duas frases sobre o dia. `evitar`: até 4 coisas curtas.\n"
             f"Escreve em {'inglês' if lingua == 'en' else 'português de Portugal'}.\nPessoa: {_perfil_texto(c, estado)}")
    d = agentes._claude(agentes.instrucoes("nutricionista"), texto, esquema=ESQUEMA, prazo=150)
    itens = [{"min": max(0, min(int(x["depois_de_acordar_min"]), 16 * 60)), "tipo": x["tipo"] if x["tipo"] in TIPOS else "cuidar",
              "texto": str(x["texto"])[:120], "detalhe": str(x["detalhe"])[:300]} for x in d.get("itens", [])[:14]]
    itens = [x for x in itens if _e_deitar(x) or desde - 5 <= x["min"] <= ate]
    if not itens:
        raise agentes.Indisponivel("O plano veio vazio.")
    valor = {"itens": itens, "resumo": str(d.get("resumo", ""))[:400], "evitar": [str(x)[:120] for x in d.get("evitar", [])[:5]],
             "assinatura": assinatura(c, estado)}
    # O plano novo tem outros passos: o que estava riscado do anterior deixa de contar.
    r = c.execute("SELECT dados FROM checkin WHERE data=?", (config.hoje().isoformat(),)).fetchone()
    if r:
        x = json.loads(r["dados"])
        x["feito"] = [i for i in x.get("feito", []) if not i.startswith("p-")]
        c.execute("UPDATE checkin SET dados=? WHERE data=?", (json.dumps(x, ensure_ascii=False), config.hoje().isoformat()))
    c.execute("INSERT OR REPLACE INTO textos VALUES(?,?,?,?)", (config.hoje().isoformat(), "plano", config.agora().isoformat(),
                                                                 json.dumps(valor, ensure_ascii=False)))


def dia(c, estado: dict, feitos: set[str]) -> dict:
    ds = config.hoje().isoformat()
    r = c.execute("SELECT texto FROM textos WHERE data=? AND tipo='plano'", (ds,)).fetchone()
    feito_por_ia = json.loads(r["texto"]) if r else None
    base = feito_por_ia["itens"] if feito_por_ia else [{"min": m, "tipo": t, "texto": x, "detalhe": d} for m, t, x, d in FIXO]
    a0, fonte = acordar(c)
    # O «Deitar» é à hora que a app recomenda; acordando tarde, os outros passos apertam-se para caberem antes.
    fim = max(deitar(c), a0 + 60)
    ultimo = max([x["min"] for x in base if not _e_deitar(x)] + [1])
    aperto = min(1.0, max(0, fim - 15 - a0) / ultimo)
    itens = []
    for i, x in enumerate(base):
        iid = f"p-{x['min']}-{i}"
        itens.append({"id": iid, "hora": _hhmm(fim if _e_deitar(x) else a0 + round(x["min"] * aperto)), "tipo": x["tipo"], "texto": x["texto"], "detalhe": x["detalhe"], "feito": iid in feitos})
    tomados = {(t["remedio"], t["hora"]) for t in c.execute("SELECT * FROM tomas WHERE data=?", (ds,))}
    for rem in remedios(c):
        for h in rem["horas"]:
            itens.append({"id": f"r-{rem['id']}-{h}", "hora": h, "tipo": "remedio", "texto": rem["nome"], "detalhe": rem["dose"], "feito": (rem["id"], h) in tomados})
    itens.sort(key=lambda x: x["hora"])
    return {"itens": itens, "acordou": _hhmm(a0), "acordou_por": fonte, "feito_para_si": bool(feito_por_ia), "resumo": (feito_por_ia or {}).get("resumo", ""),
            "evitar": (feito_por_ia or {}).get("evitar", []), "desatualizado": bool(feito_por_ia) and feito_por_ia.get("assinatura") != assinatura(c, estado)}


def tomar(c, iid: str, sim: bool) -> None:
    _, rid, hora = iid.split("-", 2)
    ds = config.hoje().isoformat()
    if sim:
        c.execute("INSERT OR REPLACE INTO tomas VALUES(?,?,?,?)", (ds, int(rid), hora, config.agora().isoformat()))
    else:
        c.execute("DELETE FROM tomas WHERE data=? AND remedio=? AND hora=?", (ds, int(rid), hora))


def lembretes(c, agora: datetime, enviar) -> int:
    """Uma mensagem por toma, na hora. Se o envio falhar, tenta na volta seguinte (até 45 minutos depois)."""
    prefs = db.ler(c, "prefs", {}) or {}
    if prefs.get("lembrar_remedios") is False or prefs.get("avisos") is False:
        return 0
    ds, minuto, n = agora.date().isoformat(), agora.hour * 60 + agora.minute, 0
    # Um antibiótico que ele tinha em casa não se lembra: o aviso é para falar com o médico.
    u = c.execute("SELECT dados FROM checkin WHERE data>=? ORDER BY data DESC", ((agora.date() - timedelta(days=7)).isoformat(),)).fetchall()
    sobra = next((d["antibiotico"] for d in (json.loads(x["dados"]) for x in u) if d.get("antibiotico")), None) == "sobra"
    for rem in remedios(c):
        if sobra and re.search(ANTIBIOTICO, rem["nome"].lower()):
            continue
        for h in rem["horas"]:
            chave = f"rem-{rem['id']}-{ds}-{h}"
            if not 0 <= minuto - _minutos(h) <= 45:
                continue
            if c.execute("SELECT 1 FROM tomas WHERE data=? AND remedio=? AND hora=?", (ds, rem["id"], h)).fetchone():
                continue
            if c.execute("SELECT 1 FROM avisos WHERE chave=?", (chave,)).fetchone():
                continue
            texto = f"💊 {h}: {rem['nome']}" + (f" ({rem['dose']})" if rem["dose"] else "")
            if enviar(texto):
                c.execute("INSERT INTO avisos(chave,data,quando,nivel,titulo,texto,porque,visto,enviado) VALUES(?,?,?,'dica',?,?,'',1,1)",
                          (chave, ds, agora.isoformat(), "Remédio", texto))
                n += 1
    return n
