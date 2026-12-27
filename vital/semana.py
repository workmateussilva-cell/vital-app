"""Os últimos 7 dias ao lado dos 7 anteriores. Só contas: nada de conclusões."""
from __future__ import annotations

from datetime import date, timedelta

from . import analise, db

# (chave, nome, unidade, casas). "sono" e "parado" são minutos e o ecrã escreve-os em horas.
MEDIDAS = (("sono", "Sono por noite", "min", 0), ("pulso_repouso", "Pulso em repouso", "bpm", 0),
           ("variabilidade", "Variabilidade do pulso", "ms", 0), ("passos", "Passos por dia", "", 0),
           ("sedentario", "Tempo parado por dia", "min", 0), ("agua", "Água por dia", "ml", 0),
           ("refeicoes", "Refeições registadas por dia", "", 1))
# Com menos dias do que isto de um lado, não se compara: um dia solto não é uma semana.
MINIMO = 4
# Antes da pulseira estes vinham do telemóvel, que conta de outra maneira.
DA_PULSEIRA = {"passos", "sedentario"}
# Só contam depois de o dia acabar: hoje ainda está a meio.
ATE_ONTEM = {"passos", "sedentario", "agua", "refeicoes"}


def _valores(c, chave: str, desde: date, ate: date) -> list[float]:
    a, b = desde.isoformat(), ate.isoformat()
    if chave == "sono":
        noites = (analise.sono(c, desde + timedelta(days=i)) for i in range((ate - desde).days + 1))
        return [s["total"] - (s.get("sestas") or 0) for s in noites if s and s["total"]]
    if chave == "agua":
        return [r[0] for r in c.execute("SELECT SUM(ml) FROM agua WHERE data BETWEEN ? AND ? GROUP BY data", (a, b))]
    if chave == "refeicoes":
        return [r[0] for r in c.execute("SELECT COUNT(*) FROM refeicoes WHERE data BETWEEN ? AND ? AND estado<>'agua' GROUP BY data", (a, b))]
    return list(db.serie(c, chave, a, b).values())


def _pulseira_desde(c) -> date | None:
    """O primeiro dia com pulso em repouso: o telemóvel não o mede."""
    d = c.execute("SELECT MIN(data) FROM dias WHERE metrica='pulso_repouso' AND valor IS NOT NULL").fetchone()[0]
    return date.fromisoformat(d) if d else None


def comparar(c, hoje: date) -> list[dict]:
    linhas, pulseira = [], _pulseira_desde(c)
    for chave, nome, unidade, casas in MEDIDAS:
        fim = hoje - timedelta(days=1) if chave in ATE_ONTEM else hoje
        agora = _valores(c, chave, fim - timedelta(days=6), fim)
        antes = _valores(c, chave, fim - timedelta(days=13), fim - timedelta(days=7))
        if chave in DA_PULSEIRA and pulseira:  # o primeiro dia é metade de cada aparelho
            corte = pulseira + timedelta(days=1)
            desde = max(corte, fim - timedelta(days=6))
            agora = _valores(c, chave, desde, fim) if desde <= fim else []
            ate = fim - timedelta(days=7)
            desde = max(corte, fim - timedelta(days=13))
            antes = _valores(c, chave, desde, ate) if desde <= ate else []
        media = lambda v: round(sum(v) / len(v), casas) if v else None
        linhas.append({"id": chave, "nome": nome, "unidade": unidade, "casas": casas,
                       "agora": media(agora), "antes": media(antes) if min(len(agora), len(antes)) >= MINIMO else None, "dias": len(agora), "dias_antes": len(antes)})
    return linhas
