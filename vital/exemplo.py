"""Dados de exemplo, num ficheiro à parte, para ver a app cheia antes de haver dados a sério."""
from __future__ import annotations

import json
import random
import threading
from datetime import datetime, time, timedelta

from . import config, db

_LOCK = threading.Lock()


def criar(cenario: str = "bem") -> None:
    """cenario: bem | alerta"""
    r, hoje = random.Random(7), config.hoje()
    # Tudo numa só transação: quem estiver a ler vê o exemplo antigo ou o novo, nunca metade.
    with _LOCK, db.abrir(True) as c:
        c.execute("BEGIN IMMEDIATE")
        for t in [x["name"] for x in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]:
            c.execute(f"DELETE FROM {t}")
        db.guardar(c, "perfil", {"nome": "Exemplo", "peso": 70, "objetivos": "Ganhar força e dormir melhor"})
        for i in range(60, -1, -1):
            d = hoje - timedelta(days=i)
            mal = cenario == "alerta" and i == 0
            ds = d.isoformat()
            for m, v in {"pulso_repouso": round(56 + r.gauss(0, 1.3) + 8 * mal), "variabilidade": 62 + r.gauss(0, 5) - 22 * mal,
                         "respiracao": 14.4 + r.gauss(0, .25) + 1.7 * mal, "temp_base": 33.9, "temp_noite": 33.9 + r.gauss(0, .13) + .8 * mal,
                         "oxigenio": 96.3 + r.gauss(0, .4), "passos": max(1500, r.gauss(8200, 2300)), "kcal": r.gauss(2450, 180),
                         "esforco": 0}.items():
                db.dia(c, ds, m, v)
            deitar = datetime.combine(d - timedelta(days=1), time(23, 20), config.FUSO) + timedelta(minutes=r.gauss(0, 28))
            total = max(330, r.gauss(452, 32))
            fases, t, resto = [], deitar, total + 22
            for tipo, m in [("LIGHT", 25), ("DEEP", 38), ("LIGHT", 40), ("REM", 18), ("AWAKE", 6), ("LIGHT", 45), ("DEEP", 30),
                            ("LIGHT", 50), ("REM", 32), ("AWAKE", 8), ("LIGHT", 60), ("REM", 40), ("AWAKE", 8), ("LIGHT", 999)]:
                m = min(m, resto)
                if m <= 0:
                    break
                fases.append([tipo, t.isoformat(), round(m, 1)])
                t, resto = t + timedelta(minutes=m), resto - m
            soma = lambda k: sum(x[2] for x in fases if x[0] == k)  # noqa: E731
            s = {"id": f"ex-{ds}", "data": ds, "inicio": deitar.isoformat(), "fim": t.isoformat(), "principal": True, "minutos": total,
                 "acordado": 22, "periodo": total + 22, "profundo": soma("DEEP"), "rem": soma("REM"), "leve": soma("LIGHT"), "fases": fases}
            c.execute("INSERT INTO sonos VALUES(?,?,?,?,1,?)", (s["id"], ds, s["inicio"], s["fim"], json.dumps(s)))
            if d.weekday() in (0, 2, 5) and i:
                tipo, nome, m, km = [("STRENGTH_TRAINING", "Força", 52, None), ("RUNNING", "Corrida", 34, 5.8), ("SOCCER", "Futebol", 70, 6.9)][(0, 2, 5).index(d.weekday())]
                ini = datetime.combine(d, time(18, 30), config.FUSO).isoformat()
                tr = {"id": f"t-{ds}", "data": ds, "inicio": ini, "tipo": tipo, "nome": nome, "minutos": m, "pulso": r.randint(118, 152),
                      "kcal": m * 8, "km": km, "zona": m, "zonas": {"light": m // 3, "moderate": m // 3, "vigorous": m // 4}}
                c.execute("INSERT INTO treinos VALUES(?,?,?,?)", (tr["id"], ds, ini, json.dumps(tr)))
                db.dia(c, ds, "esforco", m)
        base = config.agora().replace(minute=0, second=0, microsecond=0)
        for h in range(48):
            t = base - timedelta(hours=h)
            m = 54 + r.gauss(0, 2) if t.hour < 8 else 74 + r.gauss(0, 7)
            c.execute("INSERT INTO pulso VALUES(?,?,?,?)", (t.isoformat(), m - 7, m, m + 18))
        agora = config.agora().replace(second=0, microsecond=0)
        agora -= timedelta(minutes=agora.minute % 5)
        for k in range(288 * 14):
            t = agora - timedelta(minutes=5 * k)
            m = (52 + r.gauss(0, 1.6) if t.hour < 8 else 72 + r.gauss(0, 6)) + (7 if cenario == "alerta" and k < 288 else 0)
            c.execute("INSERT OR REPLACE INTO pulso_fino VALUES(?,?,?,?)", (t.isoformat(), round(m - 4), round(m, 1), round(m + 9)))
        for dias, nome, k1, k2, p, leg, av in [(0, "Iogurte com aveia e banana", 320, 420, 16, False, "boa"),
                                               (1, "Frango grelhado com arroz e salada", 520, 700, 42, True, "boa"),
                                               (1, "Tosta mista e sumo", 430, 580, 18, False, "razoavel")]:
            d = (hoje - timedelta(days=dias)).isoformat()
            c.execute("INSERT INTO refeicoes(data,quando,foto,nota,estado,dados) VALUES(?,?,NULL,'','pronta',?)", (d, d + "T09:10:00", json.dumps({
                "e_comida": True, "nome": nome, "alimentos": [], "kcal_min": k1, "kcal_max": k2, "proteina_g": p, "hidratos_g": 60,
                "gordura_g": 15, "legumes": leg, "avaliacao": av, "comentario": "Refeição de exemplo.", "melhorar": "Junte uma peça de fruta.", "duvida": ""})))
        c.execute("INSERT INTO agua(data,quando,ml) VALUES(?,?,750)", (hoje.isoformat(), config.agora().isoformat()))
        c.execute("INSERT INTO textos VALUES(?,'manha',?,?)", (hoje.isoformat(), config.agora().isoformat(),
                  "Texto de exemplo. Aqui aparece, todas as manhãs, o que a equipa concluiu da sua noite e a coisa mais útil a fazer hoje."))
        db.guardar(c, "aparelho", {"nome": "Pulseira de exemplo", "bateria": 78, "sincronizado": config.agora().isoformat()})


def garantir() -> None:
    """Cria o exemplo se ainda não existe ou se já é de outro dia."""
    with db.abrir(True) as c:
        feito = c.execute("SELECT 1 FROM dias WHERE data=?", (config.hoje().isoformat(),)).fetchone()
    if not feito:
        criar()
