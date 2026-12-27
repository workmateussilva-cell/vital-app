"""O que acontece sozinho no servidor, com o PC desligado."""
from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timedelta

from . import agentes, analise, avisos, comida, config, db, google, gripe, plano, rotina, sync

log = logging.getLogger("vital.relogio")
PASSO_S = 2 * 60         # o que muda depressa
COMPLETA = 10            # de quantas em quantas voltas se faz tudo (20 minutos)


def _uma_vez(c, tipo: str, dia: str) -> bool:
    return c.execute("SELECT 1 FROM textos WHERE tipo=? AND data=?", (tipo, dia)).fetchone() is None


def escrever(tipo: str, fazer) -> str | None:
    """Pede o texto a um agente e guarda-o. A base não fica presa enquanto o modelo pensa."""
    dia = config.hoje()
    with db.abrir() as c:
        if not _uma_vez(c, tipo, dia.isoformat()):
            return None
        dados = agentes.contexto(c, dia)
    try:
        texto = fazer(dados)
    except agentes.Indisponivel as e:
        log.warning("%s: %s", tipo, e)
        return None
    with db.abrir() as c:
        c.execute("INSERT OR REPLACE INTO textos VALUES(?,?,?,?)", (dia.isoformat(), tipo, config.agora().isoformat(), texto))
    return texto


def _saude_da_ligacao(c) -> None:
    g = google.estado()
    if g["recusado"]:
        avisos.sistema(c, "ligacao", "A pulseira deixou de enviar dados", f"Abra {config.URL} e carregue em «Entrar com a Google».")
    elif g["ligado"] and g["expira_dias"] is not None and g["expira_dias"] <= 1:
        avisos.sistema(c, "expira", "A ligação à Google acaba amanhã", f"Abra {config.URL}, vá às definições e entre outra vez.")
    ap = db.ler(c, "aparelho") or {}
    if g["ligado"] and ap.get("sincronizado"):
        t = datetime.fromisoformat(ap["sincronizado"].replace("Z", "+00:00"))
        if config.agora() - t > timedelta(hours=30):
            avisos.sistema(c, "calada", "A pulseira não sincroniza há mais de um dia", "Abra a app Google Health no telemóvel, com o Bluetooth ligado.")
        elif 9 <= config.agora().hour < 22 and config.agora() - t > timedelta(hours=4):
            avisos.sistema(c, "atrasada", "A pulseira não envia dados há horas", "Abra a app Google Health no telemóvel, com o Bluetooth ligado.")
    if g["ligado"] and ap.get("bateria") is not None and ap["bateria"] <= 20:
        avisos.sistema(c, "bateria", "A pulseira está quase sem bateria", f"Tem {ap['bateria']}%. Ponha-a a carregar antes de se deitar.")


def deitar() -> None:
    """O lembrete da hora de deitar. Regista primeiro e envia depois, fora da base."""
    with db.abrir() as c:
        r = rotina.lembrete(c, config.agora())
        if r:
            c.execute("INSERT OR REPLACE INTO textos VALUES(?,?,?,?)", (r[0], "deitar", config.agora().isoformat(), r[1]))
    if r:
        avisos.avisar(r[1])


def volta() -> None:
    ligado = google.estado()["ligado"]
    if ligado:
        try:
            sync.sincronizar()
        except google.PrecisaLigar as e:
            log.warning("google: %s", e)
    agora = config.agora()
    with db.abrir() as c:
        # Sem pulseira os avisos continuam: sintomas, febre e água não dependem dela.
        avisos.registar(c, agora.date(), agora.hour)
        gripe.lembrar(c, agora.hour)
        _saude_da_ligacao(c)
    with db.abrir() as c:
        avisos.entregar(c, agora.date(), agora.hour)
        tem_noite = analise.sono(c, agora.date()) is not None
    if ligado and tem_noite and 7 <= agora.hour < 14:
        texto = escrever("manha", agentes.resumo_dia)
        with db.abrir() as c:
            manda = db.ler(c, "prefs", {}).get("avisos") is not False
        if texto and manda and 8 <= agora.hour < 13:
            avisos.avisar(f"☀️ Bom dia\n{texto}\n\nToque e diga como acordou.")
    if ligado:
        if agora.weekday() == 6 and agora.hour >= 18:
            texto = escrever("semana", agentes.relatorio_semana)
            with db.abrir() as c:
                manda = db.ler(c, "prefs", {}).get("avisos") is not False
            if texto and manda:
                avisos.avisar("📋 A sua semana\n" + texto)
    if agora.hour >= 4:
        copia(agora)


def rapida() -> bool:
    """Só os dados que mudam ao longo do dia. Devolve False se a Google pedir para abrandar."""
    if not google.estado()["ligado"]:
        return True
    try:
        r = sync.sincronizar(rapido=True)
    except google.PrecisaLigar as e:
        log.warning("google: %s", e)
        return True
    return not any("429" in e for e in r.get("erros", {}).values())


def copia(agora) -> None:
    f = config.DADOS / "copias" / f"vital-{agora:%Y-%m-%d}.db"
    if f.exists() or not db.caminho().exists():
        return
    db.copiar(f)
    for velha in sorted(f.parent.glob("vital-*.db"))[:-14]:
        velha.unlink()


def arrancar() -> threading.Thread:
    def ciclo():
        n = 0
        while True:
            espera = PASSO_S
            try:
                if n % COMPLETA == 0:
                    volta()
                elif not rapida():
                    espera = PASSO_S * COMPLETA
            except Exception:  # noqa: BLE001 (o relógio nunca pode morrer)
                log.exception("volta do relógio falhou")
            try:  # à parte: um remédio não pode ficar por lembrar porque a Google falhou
                with db.abrir() as c:
                    plano.lembretes(c, config.agora(), avisos.avisar)
                    comida.lembrar(c, config.agora(), avisos.avisar)
            except Exception:  # noqa: BLE001
                log.exception("lembretes falharam")
            try:
                deitar()
            except Exception:  # noqa: BLE001
                log.exception("lembrete de deitar falhou")
            n += 1
            time.sleep(espera)
    t = threading.Thread(target=ciclo, name="relogio", daemon=True)
    t.start()
    return t
