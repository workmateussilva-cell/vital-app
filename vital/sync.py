"""Traz os dados da Google para a base. Repetir nunca duplica; um tipo que falhe não pára os outros."""
from __future__ import annotations

import json
import logging
import math
import threading
from datetime import date, datetime, timedelta, timezone

from . import config, db, google

log = logging.getLogger("vital.sync")
_LOCK = threading.Lock()

# tipo da Google -> (campo, {métrica nossa: campo deles})
DIARIOS = {
    "daily-resting-heart-rate": ("dailyRestingHeartRate", {"pulso_repouso": "beatsPerMinute"}),
    "daily-heart-rate-variability": ("dailyHeartRateVariability", {"variabilidade": "averageHeartRateVariabilityMilliseconds"}),
    "daily-respiratory-rate": ("dailyRespiratoryRate", {"respiracao": "breathsPerMinute"}),
    "daily-oxygen-saturation": ("dailyOxygenSaturation", {"oxigenio": "averagePercentage", "oxigenio_min": "lowerBoundPercentage"}),
    "daily-sleep-temperature-derivations": ("dailySleepTemperatureDerivations", {
        "temp_noite": "nightlyTemperatureCelsius", "temp_base": "baselineTemperatureCelsius"}),
    "daily-vo2-max": ("dailyVo2Max", {"vo2max": "vo2Max"}),
}


def _num(v):
    try:
        n = float(v)
    except (TypeError, ValueError):
        return None
    return n if math.isfinite(n) else None          # a Google manda "NaN"; a base guardava-o como vazio


def _iso(d: dict) -> str:
    return date(d["year"], d["month"], d["day"]).isoformat()


def _local(instante: str, desvio: str | None) -> datetime:
    t = datetime.fromisoformat(instante.replace("Z", "+00:00"))
    if desvio:
        return t.astimezone(timezone(timedelta(seconds=float(desvio.rstrip("s")))))
    return t.astimezone(config.FUSO)


def _seg(v: str | None) -> float:
    return float(v.rstrip("s")) if v else 0.0


def ler_sono(p: dict) -> dict:
    s = p["sleep"]
    i = s["interval"]
    ini, fim = _local(i["startTime"], i.get("startUtcOffset")), _local(i["endTime"], i.get("endUtcOffset"))
    fases, minutos = [], {}
    for f in s.get("stages", []):
        a, b = _local(f["startTime"], f.get("startUtcOffset")), _local(f["endTime"], f.get("endUtcOffset"))
        m = (b - a).total_seconds() / 60
        fases.append([f.get("type", ""), a.isoformat(), round(m, 1)])
        minutos[f.get("type", "")] = minutos.get(f.get("type", ""), 0) + m
    r = s.get("summary", {})
    dormido = _num(r.get("minutesAsleep"))
    if dormido is None:
        dormido = sum(v for k, v in minutos.items() if k in ("LIGHT", "DEEP", "REM", "ASLEEP")) or None
    meta = s.get("metadata", {})
    principal = meta.get("mainSleep", meta.get("main"))
    if principal is None:
        principal = not meta.get("nap", False)
    return {"id": p.get("dataPointName") or p.get("name") or "sono-" + i["startTime"], "data": fim.date().isoformat(),
            "inicio": ini.isoformat(), "fim": fim.isoformat(), "principal": bool(principal), "minutos": dormido,
            "acordado": _num(r.get("minutesAwake")), "periodo": _num(r.get("minutesInSleepPeriod"))
            or (fim - ini).total_seconds() / 60,
            "profundo": minutos.get("DEEP"), "rem": minutos.get("REM"), "leve": minutos.get("LIGHT"), "fases": fases}


def ler_treino(p: dict) -> dict:
    e = p["exercise"]
    i, m = e["interval"], e.get("metricsSummary", {})
    ini, fim = _local(i["startTime"], i.get("startUtcOffset")), _local(i["endTime"], i.get("endUtcOffset"))
    z = m.get("heartRateZoneDurations", {})
    return {"id": p.get("dataPointName") or p.get("name") or "treino-" + i["startTime"], "data": ini.date().isoformat(),
            "inicio": ini.isoformat(), "tipo": e.get("exerciseType", ""), "nome": e.get("displayName", ""),
            "minutos": round((_seg(e.get("activeDuration")) or (fim - ini).total_seconds()) / 60),
            "pulso": _num(m.get("averageHeartRateBeatsPerMinute")), "kcal": _num(m.get("caloriesKcal")),
            "km": round(_num(m["distanceMillimeters"]) / 1e6, 2) if m.get("distanceMillimeters") else None,
            "zona": _num(m.get("activeZoneMinutes")),
            "zonas": {k: round(_seg(z.get(k + "Time")) / 60) for k in ("light", "moderate", "vigorous", "peak") if z.get(k + "Time")}}


def _diarios(c, tipo, desde, ate):
    campo, mapa = DIARIOS[tipo]
    snake = tipo.replace("-", "_")
    n = 0
    for p in google.pontos(tipo, f'{snake}.date >= "{desde}" AND {snake}.date < "{ate}"'):
        # O documento usa dailyVo2Max no ponto; aceita-se também a outra grafia.
        v = p.get(campo) or p.get(campo.replace("Vo2", "VO2"))
        if not v:
            continue
        for nossa, deles in mapa.items():
            db.dia(c, _iso(v["date"]), nossa, _num(v.get(deles)))
        n += 1
    return n


def _totais(c, tipo, desde, ate, passo, extrair):
    n, a = 0, desde
    while a < ate:
        b = min(a + timedelta(days=passo), ate)
        for p in google.por_dia(tipo, a, b):
            for metrica, valor in extrair(p).items():
                db.dia(c, _iso(p["civilStartTime"]["date"]), metrica, valor)
            n += 1
        a = b
    return n


def _zona(p):
    z = p.get("activeZoneMinutes")
    return {} if not z else {"esforco": sum(_num(v) or 0 for v in z.values())}


def _segundos_em_min(v):
    return round(_seg(v) / 60) if v else None


def _ativos(p):
    niveis = (p.get("activeMinutes") or {}).get("activeMinutesRollupByActivityLevel")
    return {"ativo": sum(_num(x.get("activeMinutesSum")) or 0 for x in niveis)} if niveis else {}


# O que se soma por dia e se guarda tal e qual: tipo -> (dias por pedido, o que tirar de cada resposta).
MOVIMENTO = {
    "sedentary-period": (90, lambda p: {"sedentario": _segundos_em_min((p.get("sedentaryPeriod") or {}).get("durationSum"))}),
    "active-minutes": (14, _ativos),
    "floors": (90, lambda p: {"pisos": _num((p.get("floors") or {}).get("countSum"))}),
    "active-energy-burned": (90, lambda p: {"kcal_ativas": _num((p.get("activeEnergyBurned") or {}).get("kcalSum"))}),
}


def _sonos(c, desde, ate):
    # A Google recalcula sonos: guarda-se tudo primeiro e só depois se troca o intervalo.
    novos = [ler_sono(p) for p in google.pontos(
        "sleep", f'sleep.interval.civil_end_time >= "{desde}" AND sleep.interval.civil_end_time < "{ate}"', 25)]
    c.execute("DELETE FROM sonos WHERE data>=? AND data<?", (str(desde), str(ate)))
    for s in novos:
        c.execute("INSERT OR REPLACE INTO sonos VALUES(?,?,?,?,?,?)",
                  (s["id"], s["data"], s["inicio"], s["fim"], int(s["principal"]), json.dumps(s)))
    return len(novos)


def _treinos(c, desde, ate):
    novos = [ler_treino(p) for p in google.pontos(
        "exercise", f'exercise.interval.civil_start_time >= "{desde}" AND exercise.interval.civil_start_time < "{ate}"', 25)]
    c.execute("DELETE FROM treinos WHERE data>=? AND data<?", (str(desde), str(ate)))
    for t in novos:
        c.execute("INSERT OR REPLACE INTO treinos VALUES(?,?,?,?)", (t["id"], t["data"], t["inicio"], json.dumps(t)))
    return len(novos)


def _pulso(c, ate):
    fim = config.agora().astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    ini = fim - timedelta(days=3)
    pts = google.por_hora("heart-rate", ini.strftime("%Y-%m-%dT%H:%M:%SZ"), fim.strftime("%Y-%m-%dT%H:%M:%SZ"))
    for p in pts:
        h = p.get("heartRate") or {}
        if h.get("beatsPerMinuteAvg") is not None:
            c.execute("INSERT OR REPLACE INTO pulso VALUES(?,?,?,?)",
                      (_local(p["startTime"], None).isoformat(), h.get("beatsPerMinuteMin"), h["beatsPerMinuteAvg"],
                       h.get("beatsPerMinuteMax")))
    return len(pts)


def _pulso_fino(c, dias):
    """De 5 em 5 minutos, para ver a noite e o dia ao pormenor."""
    fim = config.agora().astimezone(timezone.utc).replace(second=0, microsecond=0) + timedelta(minutes=1)
    fim -= timedelta(minutes=fim.minute % 5)
    fim += timedelta(minutes=5)
    n = 0
    for p in google.por_hora("heart-rate", (fim - timedelta(days=dias)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                             fim.strftime("%Y-%m-%dT%H:%M:%SZ"), "300s"):
        h = p.get("heartRate") or {}
        if _num(h.get("beatsPerMinuteAvg")) is not None:
            c.execute("INSERT OR REPLACE INTO pulso_fino VALUES(?,?,?,?)",
                      (_local(p["startTime"], None).isoformat(), _num(h.get("beatsPerMinuteMin")), _num(h["beatsPerMinuteAvg"]),
                       _num(h.get("beatsPerMinuteMax"))))
            n += 1
    return n


def _peso(c, desde, ate):
    n = 0
    for p in google.pontos("weight", f'weight.sample_time.civil_time >= "{desde}" AND weight.sample_time.civil_time < "{ate}"'):
        w = p["weight"]
        t = w["sampleTime"]
        db.dia(c, _local(t["physicalTime"], t.get("utcOffset")).date().isoformat(), "peso", (_num(w.get("weightGrams")) or 0) / 1000 or None)
        n += 1
    return n


def _ritmo(c, desde):
    n = 0
    for p in google.pontos("irregular-rhythm-notification",
                           f'irregular_rhythm_notification.interval.start_time >= "{desde}T00:00:00Z"', 25, "list"):
        r = p["irregularRhythmNotification"]
        if any(j.get("positive") for j in r.get("alertWindows", [])):
            i = r["interval"]
            c.execute("INSERT OR IGNORE INTO ritmo VALUES(?,?)",
                      (p.get("name") or i["startTime"], _local(i["startTime"], i.get("startUtcOffset")).date().isoformat()))
            n += 1
    return n


# Valores finos da noite: tipo -> (nome no registo, o que guardar de cada um).
AMOSTRAS = {
    "heart-rate-variability": ("heartRateVariability", lambda r: {"vfc": r.get("rootMeanSquareOfSuccessiveDifferencesMilliseconds")}),
    "oxygen-saturation": ("oxygenSaturation", lambda r: {"spo2": r.get("percentage")}),
    "respiratory-rate-sleep-summary": ("respiratoryRateSleepSummary", lambda r: {
        k: (r.get(v + "SleepStats") or {}).get("breathsPerMinute") for k, v in (("resp_fundo", "deep"), ("resp_leve", "light"), ("resp_sonhos", "rem"))}),
}


def _amostras(c, tipo, desde):
    chave, tirar = AMOSTRAS[tipo]
    n = 0
    for p in google.pontos(tipo, f'{tipo.replace("-", "_")}.sample_time.civil_time >= "{desde}"'):
        r = p.get(chave) or {}
        t = r.get("sampleTime")
        if not t:
            continue
        hora = _local(t["physicalTime"], t.get("utcOffset")).isoformat()
        for nome, v in tirar(r).items():
            if _num(v):  # zero é «não medido»
                c.execute("INSERT OR REPLACE INTO amostras VALUES(?,?,?)", (nome, hora, _num(v)))
                n += 1
    return n


def _aparelho(c):
    ap = [a for a in google.aparelhos() if a.get("deviceType") == "TRACKER"] or google.aparelhos()
    if ap:
        a = max(ap, key=lambda x: x.get("lastSyncTime", ""))
        db.guardar(c, "aparelho", {"nome": a.get("deviceVersion"), "bateria": a.get("batteryLevel"), "sincronizado": a.get("lastSyncTime")})
    return len(ap)


# O que muda ao longo do dia: vai-se buscar de 2 em 2 minutos. O resto fica para a volta completa.
RAPIDOS = (*MOVIMENTO, "sleep", "exercise", "steps", "distance", "active-zone-minutes", "total-calories", "heart-rate-fino", "pairedDevices")


def sincronizar(dias: int | None = None, rapido: bool = False) -> dict:
    """Traz os últimos dias. Na primeira vez de cada tipo traz 60. Devolve o que falhou, por tipo."""
    if not _LOCK.acquire(blocking=False):
        return {"a_decorrer": True}
    try:
        with db.abrir() as c:
            com_historico = set(db.ler(c, "historico", []))
        ate = config.hoje() + timedelta(days=1)
        passos = {t: (lambda c, desde, t=t: _diarios(c, t, desde, ate)) for t in DIARIOS}
        passos.update({t: (lambda c, desde, t=t: _totais(c, t, desde, ate, *MOVIMENTO[t])) for t in MOVIMENTO})
        passos.update({
            "sleep": lambda c, desde: _sonos(c, desde, ate),
            "exercise": lambda c, desde: _treinos(c, desde, ate),
            "steps": lambda c, desde: _totais(c, "steps", desde, ate, 90, lambda p: {"passos": _num((p.get("steps") or {}).get("countSum"))}),
            "distance": lambda c, desde: _totais(c, "distance", desde, ate, 90, lambda p: {
                "km": (_num(p["distance"].get("millimetersSum")) or 0) / 1e6 if p.get("distance") else None}),
            "active-zone-minutes": lambda c, desde: _totais(c, "active-zone-minutes", desde, ate, 90, _zona),
            "total-calories": lambda c, desde: _totais(c, "total-calories", desde, ate, 14, lambda p: {"kcal": _num((p.get("totalCalories") or {}).get("kcalSum"))}),
            "heart-rate": lambda c, desde: _pulso(c, ate),
            "heart-rate-fino": lambda c, desde: _pulso_fino(c, 1 if rapido else 3 if "heart-rate-fino" in com_historico else 13),
            "weight": lambda c, desde: _peso(c, desde, ate),
            "irregular-rhythm-notification": lambda c, desde: _ritmo(c, desde),
            "pairedDevices": lambda c, desde: _aparelho(c),
        })
        passos.update({t: (lambda c, desde, t=t: _amostras(c, t, max(desde, ate - timedelta(days=3 if t in com_historico else 14)))) for t in AMOSTRAS})
        if rapido:  # só o que já tem histórico: o primeiro carregamento é da volta completa
            passos, dias = {n: f for n, f in passos.items() if n in RAPIDOS and n in com_historico}, 2
        erros, contagem = {}, {}
        for nome, passo in passos.items():
            try:
                desde = ate - timedelta(days=dias or (7 if nome in com_historico else 60))
                with db.abrir() as c:
                    contagem[nome] = passo(c, desde)
                com_historico.add(nome)
            except google.PrecisaLigar as e:
                with db.abrir() as c:
                    db.guardar(c, "sync_erro", str(e))
                raise
            except Exception as e:  # noqa: BLE001 (um tipo em baixo não pára os outros)
                erros[nome] = f"{type(e).__name__}: {str(e)[:300]}"
                log.warning("%s falhou: %s", nome, erros[nome])
        with db.abrir() as c:
            if len(erros) < len(passos):
                db.guardar(c, "sync_ok", config.agora().isoformat())
            if not rapido:
                db.guardar(c, "sync_erros", erros)
            db.guardar(c, "historico", sorted(com_historico))
            db.guardar(c, "sync_erro", None)
        return {"contagem": contagem, "erros": erros}
    finally:
        _LOCK.release()
