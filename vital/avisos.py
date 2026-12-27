"""Guarda os avisos e entrega-os no telemóvel, sem encher a cabeça a ninguém."""
from __future__ import annotations

import logging
from datetime import date

from . import analise, config, db, push

log = logging.getLogger("vital.avisos")
SINAL = {"urgente": "🚨", "medico": "🩺", "atencao": "⚠️", "dica": "💧"}
MAX_DIA = 3  # avisos normais por dia; urgentes e médicos passam sempre


def avisar(texto: str) -> bool:
    """Só pelas notificações da app. Sem telemóvel inscrito, o aviso fica à espera."""
    with db.abrir() as c:
        para = push.inscritos(c)
    return bool(para) and push.enviar(texto, para)


def registar(c, dia: date, hora: int) -> None:
    prefs = db.ler(c, "prefs", {})
    # Só lembra de beber água a quem já começou a usar a app.
    usa = c.execute("SELECT 1 FROM agua LIMIT 1").fetchone() or c.execute("SELECT 1 FROM dias LIMIT 1").fetchone()
    for a in analise.avisos(c, dia, hora):
        if a["chave"].startswith("agua-") and (prefs.get("agua") is False or not usa):
            continue
        c.execute("INSERT OR IGNORE INTO avisos(chave,data,quando,nivel,titulo,texto,porque) VALUES(?,?,?,?,?,?,?)",
                  (a["chave"], dia.isoformat(), config.agora().isoformat(), a["nivel"], a["titulo"], a["texto"], a["porque"]))


def entregar(c, dia: date, hora: int, enviar=avisar) -> int:
    prefs = db.ler(c, "prefs", {})
    if prefs.get("avisos") is False:
        return 0
    de, ate = int(prefs.get("silencio_de", 23)), int(prefs.get("silencio_ate", 8))
    calado = (hora >= de or hora < ate) if de > ate else de <= hora < ate
    ja = c.execute("SELECT COUNT(*) n FROM avisos WHERE data=? AND enviado=1 AND nivel IN('atencao','dica')", (dia.isoformat(),)).fetchone()["n"]
    n = 0
    ordem = "CASE nivel WHEN 'urgente' THEN 0 WHEN 'medico' THEN 1 WHEN 'atencao' THEN 2 ELSE 3 END"
    for a in c.execute(f"SELECT * FROM avisos WHERE data=? AND enviado=0 AND visto=0 ORDER BY {ordem}, id", (dia.isoformat(),)).fetchall():
        grave = a["nivel"] in ("urgente", "medico")
        if (calado and a["nivel"] != "urgente") or (not grave and ja >= MAX_DIA):
            continue
        if enviar(f"{SINAL[a['nivel']]} {a['titulo']}\n{a['texto']}\n\n{a['porque']}".strip()):
            c.execute("UPDATE avisos SET enviado=1 WHERE id=?", (a["id"],))
            n += 1
            ja += not grave
    return n


def sistema(c, chave: str, titulo: str, texto: str) -> None:
    """Problemas da própria app (ligação perdida, pulseira calada)."""
    dia = config.hoje().isoformat()
    c.execute("INSERT OR IGNORE INTO avisos(chave,data,quando,nivel,titulo,texto,porque) VALUES(?,?,?,?,?,?,'')",
              (f"{chave}-{dia}", dia, config.agora().isoformat(), "atencao", titulo, texto))
