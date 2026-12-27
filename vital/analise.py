"""As contas da saúde. Tudo aqui é código fixo: nenhum modelo decide, apaga ou suaviza um aviso.

Os limiares são pontos de partida prudentes (projeto aberto `vitals`, estudos com pulseiras), não um exame médico.
Comparam sempre a pessoa com ela própria, e os dias de doença não entram no seu «normal».
"""
from __future__ import annotations

import json
import statistics
from datetime import date, datetime, timedelta

from . import config, db

MIN_NOITES = 7        # antes disto não há «normal»
NOITES_SEGURAS = 14   # antes disto o «normal» é provisório

# métrica: (nome, unidade, casas, folga mínima do desvio, sentido mau: +1 subir, -1 descer)
SINAIS = {
    "pulso_repouso": ("Pulso em repouso", "bpm", 0, 1.5, +1),
    "variabilidade": ("Variabilidade do pulso", "ms", 0, 4.0, -1),
    "respiracao": ("Respiração a dormir", "por min", 1, 0.5, +1),
    "temperatura": ("Temperatura da pele", "°C", 1, 0.2, +1),
    "oxigenio": ("Oxigénio no sangue", "%", 0, 0.8, -1),
}
URGENTES = {
    "dor_peito": "dor ou aperto no peito", "falta_ar": "falta de ar", "desmaio": "desmaio",
    "confusao": "confusão ou muita dificuldade em acordar", "labios_azuis": "lábios ou cara azulados",
    "pescoco_rigido": "pescoço rígido com febre",
}
SINTOMAS = {"garganta": "garganta", "tosse": "tosse", "nariz": "nariz entupido", "dores_corpo": "dores no corpo",
            "cabeca": "dor de cabeça", "cansaco": "cansaço", "enjoo": "enjoo ou vómitos", "barriga": "barriga",
            "arrepios": "arrepios", "febre_sentida": "sensação de febre", "expetoracao": "expetoração", "rouquidao": "rouquidão",
            "espirros": "espirros", "seios": "pressão na cara ou na testa", "ouvidos": "dor de ouvidos", "olhos": "olhos a arder",
            "apetite": "sem apetite", "diarreia": "diarreia", "tonturas": "tonturas", "suores": "suores", "insonia": "não consegue dormir"}


def _d(s: str) -> date:
    return date.fromisoformat(s)


def dias_doente(c, folga_antes: int = 2, folga_depois: int = 3) -> set[str]:
    """Dias de doença, mais os de incubação e de recuperação: não contam para o «normal»."""
    fora = set()
    for r in c.execute("SELECT inicio,fim FROM doenca"):
        a, b = _d(r["inicio"]) - timedelta(days=folga_antes), (_d(r["fim"]) if r["fim"] else config.hoje()) + timedelta(days=folga_depois)
        while a <= b:
            fora.add(a.isoformat())
            a += timedelta(days=1)
    return fora


def doenca_ativa(c) -> dict | None:
    r = c.execute("SELECT * FROM doenca WHERE fim IS NULL ORDER BY id DESC LIMIT 1").fetchone()
    if not r:
        return None
    return {"id": r["id"], "inicio": r["inicio"], "dia": (config.hoje() - _d(r["inicio"])).days + 1, "nota": r["nota"]}


def serie(c, metrica: str, desde: date, ate: date) -> dict[str, float]:
    a, b = desde.isoformat(), ate.isoformat()
    if metrica != "temperatura":
        return db.serie(c, metrica, a, b)
    # Interessa a diferença para a base que a própria Google calcula; sem base, não se inventa.
    noite, base = db.serie(c, "temp_noite", a, b), db.serie(c, "temp_base", a, b)
    return {d: round(noite[d] - base[d], 2) for d in noite if d in base}


def normal(c, metrica: str, dia: date, janela: int = 45, minimo: int = MIN_NOITES) -> dict:
    """O «normal» até à véspera: o próprio dia nunca entra na conta que o julga."""
    fora = dias_doente(c)
    v = [x for d, x in serie(c, metrica, dia - timedelta(days=janela), dia - timedelta(days=1)).items() if d not in fora]
    if len(v) < minimo:
        return {"noites": len(v), "pronto": False}
    centro = statistics.median(v)
    desvio = max(statistics.median(abs(x - centro) for x in v) * 1.4826, SINAIS[metrica][3] if metrica in SINAIS else 0.01)
    return {"noites": len(v), "pronto": True, "seguro": len(v) >= NOITES_SEGURAS, "centro": centro, "desvio": desvio,
            "de": centro - 1.5 * desvio, "ate": centro + 1.5 * desvio}


def _alterado(metrica: str, valor: float, n: dict) -> bool:
    if not n["pronto"]:
        return False
    dif = valor - n["centro"]
    if metrica == "pulso_repouso":
        return dif >= 3 and dif >= 2 * n["desvio"]
    if metrica == "variabilidade":
        return valor <= n["centro"] * 0.8 and -dif >= 1.5 * n["desvio"]
    if metrica == "respiracao":
        return dif >= 1.0 and dif >= 2 * n["desvio"]
    if metrica == "temperatura":
        return dif >= 0.5 and dif >= 2 * n["desvio"]
    return -dif >= 2 and -dif >= 2 * n["desvio"]


def sinais(c, dia: date) -> list[dict]:
    saida = []
    for m, (nome, uni, casas, _, mau) in SINAIS.items():
        v = serie(c, m, dia, dia).get(dia.isoformat())
        n = normal(c, m, dia)
        saida.append({"id": m, "nome": nome, "unidade": uni, "casas": casas, "mau": mau, "valor": v, "normal": n,
                      "alterado": v is not None and _alterado(m, v, n)})
    return saida


def dia_com_dados(c, dia: date) -> date | None:
    """A última noite medida, se for de hoje ou de ontem (antes de a pulseira sincronizar)."""
    for d in (dia, dia - timedelta(days=1)):
        if c.execute("SELECT 1 FROM dias WHERE data=? AND metrica IN('pulso_repouso','variabilidade','respiracao','temp_noite') LIMIT 1",
                     (d.isoformat(),)).fetchone():
            return d
    return None


def sono(c, dia: date) -> dict | None:
    linhas = [json.loads(r["dados"]) for r in c.execute("SELECT dados FROM sonos WHERE data=?", (dia.isoformat(),))]
    if not linhas:
        return None
    p = max(linhas, key=lambda s: (s["principal"], s["minutos"] or 0))
    p["sestas"] = round(sum(s["minutos"] or 0 for s in linhas if s is not p))
    p["total"] = round((p["minutos"] or 0) + p["sestas"]) if p["minutos"] is not None or p["sestas"] else None
    return p


def _hora_deitar(s: dict) -> float:
    """Horas depois do meio-dia, para que 23h30 e 00h30 fiquem perto uma da outra."""
    t = datetime.fromisoformat(s["inicio"])
    return (t.hour + t.minute / 60 - 12) % 24


def sono_semana(c, dia: date) -> dict:
    noites = [(d, sono(c, d)) for d in (dia - timedelta(days=i) for i in range(28))]
    def med(lista):
        v = [s["total"] for _, s in lista if s and s["total"]]
        return round(sum(v) / len(v)) if v else None
    deitar = [_hora_deitar(s) for _, s in noites if s and s["principal"]]
    usual = statistics.median(deitar) if len(deitar) >= MIN_NOITES else None
    tardias = sum(1 for _, s in noites[:7] if s and usual is not None and _hora_deitar(s) > usual + 1.5)
    return {"media7": med(noites[:7]), "media28": med(noites), "curtas4": sum(1 for _, s in noites[:4] if s and s["total"] and s["total"] < 360),
            "tardias7": tardias, "deitar_usual": usual}


def carga(c, dia: date) -> dict:
    """Esforço dos últimos 7 dias contra a média semanal das 4 semanas anteriores."""
    v = db.serie(c, "esforco", (dia - timedelta(days=34)).isoformat(), dia.isoformat())
    corte = (dia - timedelta(days=6)).isoformat()
    sete = sum(x for d, x in v.items() if d >= corte)
    antes = [x for d, x in v.items() if d < corte]
    usual = sum(antes) / len(antes) * 7 if len(antes) >= 14 else None
    return {"sete": round(sete), "usual": round(usual) if usual is not None else None,
            "razao": round(sete / usual, 2) if usual and usual >= 30 else None}


def agua(c, dia: date, treinos: list[dict] | None = None) -> dict:
    perfil = db.ler(c, "perfil", {})
    peso = perfil.get("peso") or next(iter(reversed(db.serie(c, "peso", "2000-01-01", dia.isoformat()).values())), None)
    base = min(3000, max(1500, (peso or 60) * 33))
    porque = [f"base para {peso:g} kg" if peso else "base geral (falta o seu peso)"]
    if treinos is None:
        treinos = do_dia(c, "treinos", dia)
    minutos = sum(t["minutos"] for t in treinos)
    if minutos >= 20:
        base += minutos / 60 * 500
        porque.append(f"{minutos} min de treino")
    if doenca_ativa(c):
        base += 400
        porque.append("está doente")
    bebido = c.execute("SELECT COALESCE(SUM(ml),0) s FROM agua WHERE data=?", (dia.isoformat(),)).fetchone()["s"]
    return {"bebido": bebido, "meta": int(round(base / 50) * 50), "porque": porque}


def do_dia(c, tabela: str, dia: date) -> list[dict]:
    assert tabela in ("treinos", "sonos")
    return [json.loads(r["dados"]) for r in c.execute(f"SELECT dados FROM {tabela} WHERE data=? ORDER BY inicio", (dia.isoformat(),))]


def _maiuscula(t: str) -> str:
    return t[:1].upper() + t[1:]


def _porque(ss: list[dict]) -> str:
    partes = []
    for s in ss:
        d = s["valor"] - s["normal"]["centro"]
        partes.append(f"{s['nome'].lower()} {abs(d):.{s['casas']}f} {s['unidade']} {'acima' if d > 0 else 'abaixo'} do seu normal".replace(".", ","))
    return "; ".join(partes)


def _lista(ss: list[dict]) -> str:
    nomes = [s["nome"].lower() for s in ss]
    return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1]


def estado_corpo(c, dia: date) -> dict:
    """A frase grande do ecrã inicial e o que ela pede para fazer."""
    visto = dia_com_dados(c, dia)
    ss = sinais(c, visto or dia)
    alt = [s for s in ss if s["alterado"]]
    noites = max(s["normal"]["noites"] for s in ss)
    doente = doenca_ativa(c)
    s_noite = sono(c, visto or dia)
    cg = carga(c, dia)
    base = {"sinais": ss, "alterados": [s["id"] for s in alt], "noites": noites, "noites_precisas": NOITES_SEGURAS,
            "doente": doente, "dia": visto.isoformat() if visto else None, "carga": cg}
    if doente:
        if visto and noites >= MIN_NOITES and not alt and doente["dia"] > 2:
            return {**base, "nivel": "melhorar", "titulo": "A recuperar", "treino": "leve",
                    "texto": "Os sinais já voltaram ao seu normal. Se também se sente bem, pode marcar que já está bom."}
        return {**base, "nivel": "doente", "titulo": "Descanse", "treino": "nada",
                "texto": f"Está no {doente['dia']}.º dia de doença. Água, sono e nada de treino."}
    if not visto:
        return {**base, "nivel": "sem_dados", "titulo": "Sem dados desta noite", "treino": None,
                "texto": "A pulseira ainda não enviou nada. Abra a app da Google no telemóvel para ela sincronizar."}
    if noites < MIN_NOITES:
        return {**base, "nivel": "aprender", "titulo": "A aprender o seu normal", "treino": None,
                "texto": f"{noites} de {NOITES_SEGURAS} noites. Até lá mostro os valores, mas não digo se são bons ou maus."}
    if len(alt) >= 2:
        return {**base, "nivel": "alerta", "titulo": "Pode estar a ficar doente", "treino": "nada",
                "texto": "Beba mais água, durma mais cedo e não treine. Mudaram ao mesmo tempo: " + _lista(alt) + "."}
    curta = bool(s_noite and s_noite["total"] and s_noite["total"] < 360)
    qual = "desta noite" if visto == dia else "da última noite medida (a de hoje ainda não chegou)"
    if alt or curta or (cg["razao"] or 0) > 1.5:
        motivos = ([_lista(alt) + " fora do seu normal"] if alt else []) + (["dormiu menos de 6 horas"] if curta else []) + (
            ["treinou muito mais do que o costume esta semana"] if (cg["razao"] or 0) > 1.5 else [])
        t = "; ".join(motivos)
        return {**base, "nivel": "calma", "titulo": "Vá com calma hoje", "treino": "leve", "texto": _maiuscula(t) + "."}
    return {**base, "nivel": "bem", "titulo": "Está bem", "treino": "normal",
            "texto": f"Os sinais {qual} estão dentro do seu normal."}


def _aviso(chave, nivel, titulo, texto, porque=""):
    return {"chave": chave, "nivel": nivel, "titulo": titulo, "texto": texto, "porque": porque}


def _dias_alterados(c, dia: date) -> int:
    """Há quantas noites medidas seguidas existem dois ou mais sinais alterados."""
    n = 0
    for i in range(10):
        d = dia - timedelta(days=i)
        if sum(s["alterado"] for s in sinais(c, d)) < 2:
            break
        n += 1
    return n


SNS = "Ligue para o SNS 24 (808 24 24 24) ou fale com o seu médico."
QUANDO_112 = "Se tiver falta de ar, dor no peito, confusão ou lábios azulados, ligue já o 112."


def avisos(c, dia: date, hora: int) -> list[dict]:
    """Todos os avisos que hoje fazem sentido. Níveis: urgente, medico, atencao, dica."""
    a: list[dict] = []
    e = estado_corpo(c, dia)
    visto = _d(e["dia"]) if e["dia"] else None
    ds = dia.isoformat()
    doente = e["doente"]

    # --- sintomas que o próprio registou
    r = c.execute("SELECT * FROM sintomas WHERE data=? ORDER BY id DESC LIMIT 1", (ds,)).fetchone()
    if r:
        graves = [URGENTES[s] for s in json.loads(r["lista"]) if s in URGENTES]
        if graves:
            a.append(_aviso(f"urgente-{ds}", "urgente", "Ligue 112",
                            "Registou " + " e ".join(graves) + ". Isto não espera pela pulseira: ligue 112 agora.", "Sintoma marcado por si."))
    febres = [x["data"] for x in c.execute("SELECT data,MAX(febre) f FROM sintomas WHERE data>? GROUP BY data HAVING f>=38 ORDER BY data DESC",
                                           ((dia - timedelta(days=5)).isoformat(),))]
    if r and (r["febre"] or 0) >= 40:
        a.append(_aviso(f"febre-alta-{ds}", "medico", "Febre muito alta", SNS + " " + QUANDO_112, "Mediu " + f"{r['febre']:g}".replace(".", ",") + " °C."))
    elif len(febres) >= 3 and febres[0] == ds:
        a.append(_aviso(f"febre-dias-{ds}", "medico", "Febre há 3 dias", SNS, "Registou 38 °C ou mais em três dias dos últimos cinco."))

    # --- valores que pedem um médico, qualquer que seja o «normal»
    for rr in c.execute("SELECT * FROM ritmo WHERE data>=?", ((dia - timedelta(days=7)).isoformat(),)):
        a.append(_aviso(f"ritmo-{rr['id']}", "medico", "A pulseira viu um ritmo irregular",
                        "Pode ser fibrilhação auricular ou só um engano da medição. Marque consulta e mostre este registo. " + QUANDO_112,
                        f"Aviso da Google no dia {_d(rr['data']):%d/%m}."))
    if visto:
        tres = [visto - timedelta(days=i) for i in range(3)]
        ox = [x for x in (serie(c, "oxigenio", d, d).get(d.isoformat()) for d in tres[:2]) if x is not None]
        if len(ox) == 2 and max(ox) < 90:
            a.append(_aviso(f"oxigenio-{visto}", "medico", "Oxigénio baixo duas noites seguidas",
                            "A pulseira pode enganar-se. Confirme com um oxímetro de dedo (há nas farmácias) e " + SNS[0].lower() + SNS[1:] + " " + QUANDO_112,
                            f"Média de {ox[0]:.0f}% e {ox[1]:.0f}% a dormir."))
        rep = [x for x in (serie(c, "pulso_repouso", d, d).get(d.isoformat()) for d in tres) if x is not None]
        if len(rep) >= 2 and min(rep[:2]) >= 100:
            a.append(_aviso(f"pulso100-{visto}", "medico", "Pulso em repouso muito alto", SNS + " " + QUANDO_112,
                            f"{rep[0]:.0f} e {rep[1]:.0f} bpm em repouso, em dois dias seguidos."))
        n = normal(c, "pulso_repouso", tres[-1])
        if len(rep) == 3 and n["pronto"] and min(rep) >= n["centro"] + 10 and min(rep) < 100:
            a.append(_aviso(f"pulso10-{visto}", "medico", "Pulso alto há três dias", "Se não há uma razão clara, fale com o seu médico.",
                            f"Pelo menos 10 bpm acima do seu normal ({n['centro']:.0f})."))
        seguidas = _dias_alterados(c, visto)
        if seguidas >= 5:
            a.append(_aviso(f"longo-{visto}", "medico", "Sinais alterados há 5 noites", SNS, "Dois ou mais sinais fora do seu normal, noite após noite."))
        elif e["nivel"] == "alerta":
            a.append(_aviso(f"doenca-{visto}", "atencao", "Pode estar a ficar doente",
                            "Beba mais água, durma mais cedo e não treine hoje. Se tiver sintomas, registe-os.",
                            _maiuscula(_porque([s for s in e["sinais"] if s["alterado"]])) + "."))
    if doente and doente["dia"] >= 8:
        a.append(_aviso(f"doente8-{doente['id']}", "medico", "Está doente há mais de uma semana", SNS, f"Marcou o início em {_d(doente['inicio']):%d/%m}."))

    # --- hábitos
    if visto and not doente:
        ss = sono_semana(c, visto)
        semana = f"{visto.isocalendar().year}-{visto.isocalendar().week}"
        if ss["curtas4"] >= 3:
            a.append(_aviso(f"sono-{semana}", "atencao", "Anda a dormir pouco", "Hoje deite-se uma hora mais cedo.", "Menos de 6 horas em 3 das últimas 4 noites."))
        elif ss["tardias7"] >= 3:
            a.append(_aviso(f"tarde-{semana}", "dica", "Tem saído ou ficado acordado até tarde", "Escolha uma noite esta semana para se deitar à hora do costume.",
                            f"{ss['tardias7']} noites nos últimos 7 dias com mais de hora e meia de atraso."))
        rz = e["carga"]["razao"]
        if rz and rz > 1.5:
            a.append(_aviso(f"carga-{semana}", "atencao", "Está a puxar demasiado", "Faça hoje um dia leve ou de descanso.",
                            f"Esta semana tem {rz:.1f} vezes o esforço habitual.".replace(".", ",", 1)))
    ag = agua(c, dia)
    esperado = {13: 0.35, 17: 0.6, 20: 0.8}
    for h, parte in esperado.items():
        if h <= hora < h + 2 and ag["bebido"] < ag["meta"] * parte:
            a.append(_aviso(f"agua-{ds}-{h}", "dica", "Beba água", f"Regista {ag['bebido']} ml de {ag['meta']} ml. Beba um copo agora.",
                            "Estimativa: " + ", ".join(ag["porque"]) + ". A pulseira não mede hidratação."))
    from . import gripe          # aqui para não se importarem em círculo
    return a + gripe.avisos(c, dia)
