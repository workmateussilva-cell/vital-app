"""As noites como a equipa as lê: cada uma com o nome certo e os seus valores juntos.

Com datas soltas o modelo trocava a noite passada pela anterior e juntava números de noites diferentes.
"""
from __future__ import annotations

from datetime import date, timedelta

from . import analise

MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")


def nome(d: date) -> str:
    a = d - timedelta(days=1)
    inicio = str(a.day) if a.month == d.month else f"{a.day} de {MESES[a.month - 1]}"
    return f"noite de {inicio} para {d.day} de {MESES[d.month - 1]}"


def _noite(s: dict) -> dict:
    d = date.fromisoformat(s["data"])
    horas = lambda m: None if m is None else f"{int(m) // 60}h{int(m) % 60:02d}"
    return {"noite": nome(d), "deitou": s["inicio"][11:16], "acordou": s["fim"][11:16], "dormiu": horas(None if s["total"] is None else s["total"] - (s.get("sestas") or 0)),
            "sono_profundo": horas(s["profundo"]), "sono_dos_sonhos": horas(s["rem"]), "sono_leve": horas(s.get("leve")),
            "acordado_a_meio": horas(s.get("acordado")), **({"sestas_a_parte": horas(s["sestas"])} if s.get("sestas") else {})}


def para_equipa(c, dia: date, quantas: int = 14, hora: int = 12) -> dict:
    lista = [s for s in (analise.sono(c, dia - timedelta(days=i)) for i in range(quantas)) if s]
    if not lista:
        return {"ultima_noite": None, "aviso_sono": "Ainda não há nenhuma noite registada."}
    de_hoje = lista[0]["data"] == dia.isoformat()
    ultima = _noite(lista[0])
    # De madrugada a noite de hoje ainda está a acontecer: não "faltou".
    cedo = hora < 6 and lista[0]["data"] == (dia - timedelta(days=1)).isoformat()
    if de_hoje:
        ultima["qual"] = f"a noite passada (esta noite): acordou hoje às {ultima['acordou']}"
        aviso = {}
    elif cedo:
        ultima["qual"] = "a última noite (é de madrugada e a que começa agora ainda não está registada)"
        aviso = {}
    else:
        aviso = {"aviso_sono": f"A {nome(dia)}, a que acabaria hoje, NÃO chegou da pulseira. A mais recente é a {ultima['noite']}: "
                               "não lhe chames «esta noite» nem «a noite passada»; diz que a de hoje ainda não chegou."}
    return {("ultima_noite" if de_hoje or cedo else "noite_mais_recente"): ultima, "noites_anteriores": [_noite(s) for s in lista[1:]], **aviso}
