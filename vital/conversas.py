"""Conversas com a equipa: histórico, escolha da IA e respostas em segundo plano.

A pergunta grava-se logo e a resposta chega depois: o telefone não fica à espera de um pedido de um minuto.
"""
from __future__ import annotations

import json
import logging
import re
import threading

from . import agentes, analise, config, db, memoria

log = logging.getLogger("vital")
IAS = {"rapida": "haiku", "normal": "sonnet", "profunda": "opus"}
MAX_ANEXOS = 4


def _anexos_de(c, mid: int) -> list[dict]:
    return [dict(r) for r in c.execute("SELECT id,nome,tipo FROM anexos WHERE conversa=?", (mid,))]


def lista(c, procura: str = "") -> list[dict]:
    p = f"%{procura.strip()[:60]}%"
    return [dict(r) for r in c.execute(
        "SELECT id,titulo,mexida,(SELECT COUNT(*) FROM conversa m WHERE m.cid=k.id) AS n FROM conversas k "
        "WHERE (titulo LIKE ? OR EXISTS(SELECT 1 FROM conversa m WHERE m.cid=k.id AND m.texto LIKE ?)) ORDER BY mexida DESC, id DESC LIMIT 100", (p, p))]


def abrir(c, cid: int | None) -> dict:
    """A conversa pedida, ou a mais recente. `cid=0` é uma conversa nova, ainda vazia."""
    if cid is None:
        r = c.execute("SELECT id FROM conversas ORDER BY mexida DESC, id DESC LIMIT 1").fetchone()
        cid = r["id"] if r else 0
    k = c.execute("SELECT * FROM conversas WHERE id=?", (cid,)).fetchone()
    msgs = [{key: r[key] for key in ("id", "quando", "quem", "texto", "estado", "fase")} for r in
            reversed(c.execute("SELECT * FROM conversa WHERE cid=? ORDER BY id DESC LIMIT 100", (cid,)).fetchall())]
    for m in msgs:
        m["anexos"] = _anexos_de(c, m["id"])
    return {"conversa": cid if k else 0, "titulo": k["titulo"] if k else "", "mensagens": msgs}


def _nova(c, titulo: str) -> int:
    agora = config.agora().isoformat()
    return c.execute("INSERT INTO conversas(titulo,criada,mexida) VALUES(?,?,?)", (titulo, agora, agora)).lastrowid


def _inserir(c, cid: int, quem: str, texto: str, **extra) -> int:
    agora = config.agora().isoformat()
    c.execute("UPDATE conversas SET mexida=? WHERE id=?", (agora, cid))
    campos = {"quando": agora, "quem": quem, "texto": texto, "cid": cid, **extra}
    return c.execute(f"INSERT INTO conversa({','.join(campos)}) VALUES({','.join('?' * len(campos))})", list(campos.values())).lastrowid


def enviar(texto: str, agente: str | None = None, ids: list | None = None, ia: str = "normal",
           cid: int | None = None, chave: str = "", internet: bool = True) -> dict:
    texto = texto.strip()[:2000]
    ids = [x for x in (ids or []) if isinstance(x, int)][:MAX_ANEXOS]
    if not texto and ids:
        texto = "Veja o que enviei."
    if not texto:
        raise ValueError("Escreva a pergunta.")
    with db.abrir() as c:
        if chave:  # o mesmo envio repetido não duplica a pergunta
            r = c.execute("SELECT id,cid FROM conversa WHERE chave=?", (chave[:60],)).fetchone()
            if r:
                return {"conversa": r["cid"], "id": r["id"]}
        if not cid or not c.execute("SELECT 1 FROM conversas WHERE id=?", (cid,)).fetchone():
            cid = _nova(c, " ".join(texto.split())[:60])
        pedido = {"agente": agente, "ia": ia if ia in IAS else "normal", "internet": internet, "tentativas": 0}
        mid = _inserir(c, cid, "eu", texto, estado="a_responder", fase="A ver os seus dados", pedido=json.dumps(pedido), chave=chave[:60] or None)
        for i in ids:
            c.execute("UPDATE anexos SET conversa=? WHERE id=? AND conversa IS NULL", (mid, i))
    ml = agua_dita(texto) if not ids else None
    if ml:
        _registar_agua(mid, cid, ml)
    elif agentes.urgencia(texto):  # o aviso de 112 não espera por ninguém
        responder(mid)
    else:
        _lancar(mid)
    return {"conversa": cid, "id": mid}


_QUANTOS = {"um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "meio": .5, "meia": .5}
_AGUA = re.compile(r"(?:ja )?(?:bebi|tomei)(?: agora)?(?: mais)? (" + "|".join(_QUANTOS) + r"|\d{1,4}) ?(copos?|garrafas?|litros?|l|ml|cl)(?: de)? agua(?: agora)?[ .!]*")
_MEDIDA = {"copo": 250, "garrafa": 500, "litro": 1000, "l": 1000, "ml": 1, "cl": 10}


def agua_dita(texto: str) -> int | None:
    """Só quando a frase inteira é isto: «bebi dois copos de água». Tudo o resto vai para a equipa."""
    m = _AGUA.fullmatch(agentes._simples(texto).strip())
    if not m:
        return None
    n, medida = m.groups()
    ml = round((_QUANTOS.get(n) or int(n)) * _MEDIDA[medida if medida in _MEDIDA else medida.rstrip("s")])
    return ml if 30 <= ml <= 3000 else None


def _registar_agua(mid: int, cid: int, ml: int) -> None:
    agora = config.agora()
    with db.abrir() as c:
        c.execute("INSERT INTO agua(data,quando,ml) VALUES(?,?,?)", (agora.date().isoformat(), agora.isoformat(), ml))
        a = analise.agua(c, agora.date())
        _inserir(c, cid, "coordenador", f"Registado, senhor: {ml} ml de água às {agora:%H:%M}. Hoje vai em {a['bebido']} de {a['meta']} ml.")
        c.execute("UPDATE conversa SET estado=NULL, fase=NULL WHERE id=?", (mid,))


def _lancar(mid: int) -> None:
    threading.Thread(target=responder, args=(mid,), daemon=True, name=f"resposta-{mid}").start()


def _marcar(mid: int, estado: str | None, fase: str | None) -> None:
    with db.abrir() as c:
        c.execute("UPDATE conversa SET estado=?, fase=? WHERE id=?", (estado, fase, mid))


def responder(mid: int) -> None:
    try:
        with db.abrir() as c:
            m = c.execute("SELECT * FROM conversa WHERE id=?", (mid,)).fetchone()
            if not m or m["estado"] != "a_responder":
                return
            p = json.loads(m["pedido"] or "{}")
            dados = agentes.contexto(c, config.hoje())
            prefs = db.ler(c, "prefs", {}) or {}
            antes = [dict(r) for r in reversed(c.execute(
                "SELECT quem,texto,quando FROM conversa WHERE cid=? AND id<? AND estado IS NULL ORDER BY id DESC LIMIT 8", (m["cid"], mid)).fetchall())]
            rows = c.execute("SELECT * FROM anexos WHERE conversa=?", (mid,)).fetchall()
            if not rows:  # numa pergunta de seguimento volta a ver o que foi enviado há pouco, nesta conversa
                rows = c.execute("SELECT * FROM anexos WHERE conversa=(SELECT MAX(a.conversa) FROM anexos a WHERE a.conversa IN "
                                 "(SELECT id FROM conversa WHERE cid=? AND id<? ORDER BY id DESC LIMIT 8))", (m["cid"], mid)).fetchall()
        anexos = [(r["nome"], r["tipo"], (config.DADOS / "anexos" / r["ficheiro"]).read_bytes()) for r in rows]
        aprender = prefs.get("memoria") is not False and not anexos
        with db.abrir() as c:
            lembra = memoria.texto(c)
        quem, resposta = agentes.responder(
            dados, antes, m["texto"], p.get("agente"), anexos, prefs.get("lingua", "pt"),
            p.get("internet", True) and prefs.get("internet") is not False,
            modelo=IAS.get(p.get("ia")), fase=lambda f: _marcar(mid, "a_responder", f),
            dele=lembra,
            pedir=memoria.PEDIDO if aprender else "")
        resposta, factos = memoria.extrair(resposta, m["texto"])
        with db.abrir() as c:
            if not c.execute("SELECT 1 FROM conversa WHERE id=?", (mid,)).fetchone():
                return  # apagou a conversa enquanto se respondia
            novos = [f for f in factos if aprender and memoria.juntar(c, f, "conversa")]
            if novos:
                resposta += f"\n\nGuardei: {'; '.join(novos)}. Pode apagar em Mais, «O que a equipa sabe»."
            _inserir(c, m["cid"], quem, resposta)
            c.execute("UPDATE conversa SET estado=NULL, fase=NULL WHERE id=?", (mid,))
    except agentes.Indisponivel as e:
        _marcar(mid, "falhou", str(e))
    except Exception:  # noqa: BLE001 (a pergunta nunca pode ficar presa em "a responder")
        log.exception("resposta %s falhou", mid)
        _marcar(mid, "falhou", "Algo falhou a preparar a resposta.")


def repetir(mid: int) -> None:
    with db.abrir() as c:
        n = c.execute("UPDATE conversa SET estado='a_responder', fase='A ver os seus dados' WHERE id=? AND estado='falhou'", (mid,)).rowcount
    if n:
        _lancar(mid)


def retomar() -> None:
    """No arranque: o que um reinício interrompeu responde-se outra vez, uma só vez."""
    with db.abrir() as c:
        pendentes = c.execute("SELECT id,pedido FROM conversa WHERE estado='a_responder'").fetchall()
        for r in pendentes:
            p = json.loads(r["pedido"] or "{}")
            p["tentativas"] = p.get("tentativas", 0) + 1
            c.execute("UPDATE conversa SET pedido=?, estado=?, fase=? WHERE id=?",
                      (json.dumps(p), *(("a_responder", "A retomar") if p["tentativas"] < 2 else ("falhou", "A resposta foi interrompida.")), r["id"]))
    for r in pendentes:
        _lancar(r["id"])


def renomear(c, cid: int, titulo: str) -> None:
    titulo = " ".join(str(titulo).split())[:60]
    if not titulo:
        raise ValueError("Escreva um nome.")
    c.execute("UPDATE conversas SET titulo=? WHERE id=?", (titulo, cid))


def apagar(c, cid: int) -> None:
    for r in c.execute("SELECT ficheiro FROM anexos WHERE conversa IN (SELECT id FROM conversa WHERE cid=?)", (cid,)).fetchall():
        (config.DADOS / "anexos" / r["ficheiro"]).unlink(missing_ok=True)
    c.execute("DELETE FROM anexos WHERE conversa IN (SELECT id FROM conversa WHERE cid=?)", (cid,))
    c.execute("DELETE FROM conversa WHERE cid=?", (cid,))
    c.execute("DELETE FROM conversas WHERE id=?", (cid,))
