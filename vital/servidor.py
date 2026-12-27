"""Servidor da app. Só ouve neste computador; quem o mostra ao telemóvel é a rede privada Tailscale."""
from __future__ import annotations

import gzip
import hmac
import io
import zipfile
import hashlib
import json
import logging
import mimetypes
import re
import secrets
import tempfile
import threading
import urllib.parse
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import agentes, analise, avisos, comida as diario, config, conversas, db, exemplo, google, gripe, push, painel, plano, relogio, rotina, semana, sync, traducao
from . import diario as habitos, memoria, padroes, recuperacao

log = logging.getLogger("vital")
WEB = config.RAIZ / "web"
MAX_CORPO = 12 * 1024 * 1024
def _versao() -> str:
    h = hashlib.sha1()
    for f in sorted(WEB.glob("*")):
        h.update(f.name.encode() + f.read_bytes())
    return h.hexdigest()[:10]


VERSAO = _versao()
SERIES = {**{k: v[:3] for k, v in analise.SINAIS.items()}, "passos": ("Passos", "", 0), "esforco": ("Minutos de esforço", "min", 0),
          "sono": ("Sono", "min", 0), "peso": ("Peso", "kg", 1), "vo2max": ("Capacidade física (VO2 máx.)", "", 0), "kcal": ("Energia gasta", "kcal", 0),
          "km": ("Distância", "km", 1), "sedentario": ("Tempo parado", "min", 0), "ativo": ("Tempo a mexer", "min", 0),
          "pisos": ("Pisos subidos", "", 0), "kcal_ativas": ("Energia gasta a mexer", "kcal", 0)}


class Mau(ValueError):
    """Pedido que não faz sentido; a mensagem é para a pessoa ler."""


# ------------------------------------------------------------------ respostas
def refeicao_json(r) -> dict:
    return {"id": r["id"], "quando": r["quando"], "data": r["data"], "foto": bool(r["foto"]), "nota": r["nota"],
            "estado": r["estado"], **({"tipo": r["tipo"]} if "tipo" in r.keys() and r["tipo"] else {}), **json.loads(r["dados"] or "{}")}


def hoje(c) -> dict:
    d = config.hoje()
    e = analise.estado_corpo(c, d)
    noite = date.fromisoformat(e["dia"]) if e["dia"] else d
    ds = d.isoformat()
    def texto(tipo, desde):
        r = c.execute("SELECT * FROM textos WHERE tipo=? AND data>=? ORDER BY data DESC LIMIT 1", (tipo, desde)).fetchone()
        return dict(r) if r else None
    refs = [json.loads(r["dados"] or "{}") for r in c.execute("SELECT dados FROM refeicoes WHERE data=? AND estado='pronta'", (ds,))]
    return {"data": ds, "corpo": e, "sono": analise.sono(c, d) or analise.sono(c, noite), "sono_semana": analise.sono_semana(c, noite),
            "agua": analise.agua(c, d), "passos": db.serie(c, "passos", ds, ds).get(ds),
            "refeicoes": {"n": len(refs), "kcal": [sum(x.get("kcal_min", 0) for x in refs), sum(x.get("kcal_max", 0) for x in refs)],
                          "proteina": sum(x.get("proteina_g", 0) for x in refs),
                          "registadas": [r["tipo"] or diario.tipo_da_hora(r["quando"]) for r in c.execute("SELECT tipo,quando FROM refeicoes WHERE data=? AND estado<>'agua'", (ds,))]},
            "avisos": [dict(r) for r in c.execute("SELECT * FROM avisos WHERE visto=0 AND data>=? ORDER BY CASE nivel WHEN 'urgente' THEN 0 "
                                                  "WHEN 'medico' THEN 1 WHEN 'atencao' THEN 2 ELSE 3 END, id DESC LIMIT 6",
                                                  ((d - timedelta(days=2)).isoformat(),)) if r["nivel"] != "dica" or r["data"] == ds],
            "manha": texto("manha", ds), "semana": texto("semana", (d - timedelta(days=6)).isoformat()),
            "aparelho": db.ler(c, "aparelho"), "sync": db.ler(c, "sync_ok"), "sync_erros": db.ler(c, "sync_erros", {}),
            "perfil": db.ler(c, "perfil", {}), "gripe": gripe.painel(c), "deitar": rotina.hora_deitar(c, d),
            "recuperacao": recuperacao.hoje(c, e, recuperacao.meta_sono(c)),
            "diario": habitos.estado(c)["itens"], "lingua": (db.ler(c, "prefs", {}) or {}).get("lingua", "pt")}


def serie(c, metrica: str, dias: int) -> dict:
    if metrica not in SERIES:
        raise Mau("Não conheço esse valor.")
    dias = min(max(dias, 7), 180)
    d = config.hoje()
    ini = d - timedelta(days=dias - 1)
    if metrica == "sono":
        v = {}
        for i in range(dias):
            x = ini + timedelta(days=i)
            s = analise.sono(c, x)
            if s and s["total"]:
                v[x.isoformat()] = s["total"]
    else:
        v = analise.serie(c, metrica, ini, d)
    n = analise.normal(c, metrica, d) if metrica in analise.SINAIS else None
    nome, uni, casas = SERIES[metrica]
    return {"id": metrica, "nome": nome, "unidade": uni, "casas": casas, "inicio": ini.isoformat(), "fim": d.isoformat(), "valores": v,
            "normal": n, "doente": sorted(x for x in analise.dias_doente(c, 0, 0) if ini.isoformat() <= x <= d.isoformat())}


def treino(c) -> dict:
    d = config.hoje()
    desde = (d - timedelta(days=60)).isoformat()
    return {"corpo": {k: v for k, v in analise.estado_corpo(c, d).items() if k in ("nivel", "treino", "titulo", "texto", "carga")},
            "treinos": [json.loads(r["dados"]) for r in c.execute("SELECT dados FROM treinos WHERE data>=? ORDER BY inicio DESC LIMIT 40", (desde,))]}


def comida(c) -> dict:
    linhas = [refeicao_json(r) for r in c.execute("SELECT * FROM refeicoes WHERE data>=? ORDER BY quando DESC, id DESC",
                                                 ((config.hoje() - timedelta(days=13)).isoformat(),))]
    for r in linhas:
        r["tipo"] = r.get("tipo") or diario.tipo_da_hora(r["quando"])
    return {"refeicoes": linhas, "hoje": config.hoje().isoformat(), "agua": analise.agua(c, config.hoje()), **diario.resumo(c, linhas)}


# ------------------------------------------------------------------ ações
def analisar_refeicao(rid: int) -> None:
    with db.abrir() as c:
        r = c.execute("SELECT * FROM refeicoes WHERE id=?", (rid,)).fetchone()
        perfil = db.ler(c, "perfil", {})
    if not r:
        return
    try:
        img = (config.DADOS / "fotos" / r["foto"]).read_bytes() if r["foto"] else None
        d = agentes.refeicao(img, r["nota"], perfil)
        estado = "pronta" if d["e_comida"] else "nao_comida"
        ml = d.get("agua_ml") or 0
    except (agentes.Indisponivel, OSError) as e:
        d, estado, ml = {"erro": str(e)}, "falhou", 0
    with db.abrir() as c:
        velha = c.execute("SELECT data,quando,dados FROM refeicoes WHERE id=?", (rid,)).fetchone()
        if not velha:
            return  # apagou-a enquanto se analisava
        _tirar_agua(c, velha)  # repetir a análise não soma a água duas vezes
        if 50 <= ml <= 2000:
            d["agua_id"] = c.execute("INSERT INTO agua(data,quando,ml) VALUES(?,?,?)", (velha["data"], velha["quando"], ml)).lastrowid
            if not d["e_comida"]:
                estado = "agua"
        c.execute("UPDATE refeicoes SET estado=?, dados=? WHERE id=?", (estado, json.dumps(d, ensure_ascii=False), rid))


def _tirar_agua(c, r) -> None:
    wid = json.loads(r["dados"] or "{}").get("agua_id")
    if wid:
        c.execute("DELETE FROM agua WHERE id=?", (wid,))


def mudar_quando(c, rid: int, quando: str | None, tipo: str | None) -> dict:
    r = c.execute("SELECT * FROM refeicoes WHERE id=?", (rid,)).fetchone()
    if not r:
        raise Mau("Essa refeição já não existe.")
    try:
        q = diario.momento(quando) if quando else datetime.fromisoformat(r["quando"])
    except ValueError as e:
        raise Mau(str(e)) from None
    c.execute("UPDATE refeicoes SET data=?, quando=?, tipo=? WHERE id=?",
              (q.date().isoformat(), q.isoformat(), tipo if tipo in diario.TIPOS else diario.tipo_da_hora(q.isoformat()), rid))
    wid = json.loads(r["dados"] or "{}").get("agua_id")
    if wid:
        c.execute("UPDATE agua SET data=?, quando=? WHERE id=?", (q.date().isoformat(), q.isoformat(), wid))
    return {"ok": True}


def _inteiro(v, minimo, maximo, nome) -> int:
    try:
        n = int(v)
    except (TypeError, ValueError):
        raise Mau(f"Falta {nome}.") from None
    if not minimo <= n <= maximo:
        raise Mau(f"{nome[0].upper() + nome[1:]} tem de ficar entre {minimo} e {maximo}.")
    return n


def _data_passada(v) -> str:
    try:
        d = date.fromisoformat(str(v))
    except ValueError:
        raise Mau("A data não é válida.") from None
    if not config.hoje() - timedelta(days=60) <= d <= config.hoje():
        raise Mau("A data tem de ser dos últimos 60 dias.")
    return d.isoformat()


def _prefs(c, p: dict) -> None:
    """Junta ao que já lá está: guardar o perfil não pode apagar a língua nem as horas de silêncio."""
    novo = dict(db.ler(c, "prefs", {}) or {})
    for chave, nome in (("avisos", "avisos"), ("lembrar_agua", "agua"), ("lembrar_remedios", "lembrar_remedios"), ("lembrar_refeicoes", "lembrar_refeicoes"), ("internet", "internet"), ("lembrar_deitar", "lembrar_deitar"), ("memoria", "memoria")):
        if chave in p:
            novo[nome] = bool(p[chave])
    if "lingua" in p and p["lingua"] in traducao.LINGUAS:
        novo["lingua"] = p["lingua"]
    for chave, lo, hi in (("silencio_de", 0, 23), ("silencio_ate", 0, 23), ("meta_passos", 1000, 40000), ("meta_sono", 4, 12)):
        if p.get(chave) not in (None, ""):
            novo[chave] = _inteiro(p[chave], lo, hi, "o valor")
    db.guardar(c, "prefs", novo)


def acao(c, rota: str, p: dict) -> dict:
    agora = config.agora()
    ds = agora.date().isoformat()
    if rota == "/api/agua":
        cur = c.execute("INSERT INTO agua(data,quando,ml) VALUES(?,?,?)", (ds, agora.isoformat(), _inteiro(p.get("ml"), 50, 2000, "a quantidade")))
        return {"ok": True, "id": cur.lastrowid}
    elif rota == "/api/diario":
        try:
            habitos.guardar(c, p.get("dia"), p.get("itens", []))
        except ValueError as e:
            raise Mau(str(e)) from None
        avisos.registar(c, agora.date(), agora.hour)
    elif rota in ("/api/memoria", "/api/memoria/apagar"):
        id_ = None if p.get("id") is None else _inteiro(p["id"], 1, 10**9, "o registo")
        if rota.endswith("apagar"):
            if id_ is None and not p.get("tudo"):
                raise Mau("Escolha o que apagar.")
            memoria.apagar(c, id_)
        else:
            try:
                memoria.guardar(c, id_, p.get("texto", ""))
            except ValueError as e:
                raise Mau(str(e)) from None
    elif rota in ("/api/experiencia", "/api/experiencia/terminar"):
        try:
            padroes.terminar(c) if rota.endswith("terminar") else padroes.comecar(c, str(p.get("chave", "")))
        except ValueError as e:
            raise Mau(str(e)) from None
    elif rota == "/api/agua/desfazer":
        if p.get("id") is not None:  # o "Anular" apaga o que acabou de juntar, não outro
            c.execute("DELETE FROM agua WHERE id=?", (_inteiro(p["id"], 1, 10**9, "o registo"),))
        else:
            c.execute("DELETE FROM agua WHERE id=(SELECT MAX(id) FROM agua WHERE data=?)", (ds,))
    elif rota == "/api/refeicao/outra_vez":
        return outra_vez(c, _inteiro(p.get("id"), 1, 10**9, "a refeição"), p.get("quando"), p.get("tipo"))
    elif rota in ("/api/conversa/nome", "/api/conversa/apagar"):
        cid = _inteiro(p.get("id"), 1, 10**9, "a conversa")
        try:
            conversas.renomear(c, cid, p.get("titulo", "")) if rota.endswith("nome") else conversas.apagar(c, cid)
        except ValueError as e:
            raise Mau(str(e)) from None
    elif rota == "/api/doente":
        if p.get("doente"):
            if not analise.doenca_ativa(c):
                c.execute("INSERT INTO doenca(inicio,fim,nota) VALUES(?,NULL,?)", (_data_passada(p.get("desde") or ds), str(p.get("nota", ""))[:300]))
        else:
            # Hoje já conta como dia bom, mas uma doença dura pelo menos o dia em que começou.
            ontem = (agora.date() - timedelta(days=1)).isoformat()
            c.execute("UPDATE doenca SET fim=MAX(inicio,?) WHERE fim IS NULL", (ontem,))
    elif rota == "/api/sintomas":
        lista = [s for s in p.get("lista", []) if s in analise.SINTOMAS or s in analise.URGENTES]
        febre = p.get("febre")
        if febre not in (None, ""):
            try:
                febre = float(str(febre).replace(",", "."))
            except ValueError:
                raise Mau("A temperatura não é um número.") from None
            if not 34 <= febre <= 43:
                raise Mau("A temperatura tem de ficar entre 34 e 43 °C.")
        else:
            febre = None
        c.execute("INSERT INTO sintomas(data,quando,lista,febre,nota) VALUES(?,?,?,?,?)",
                  (ds, agora.isoformat(), json.dumps(lista), febre, str(p.get("nota", ""))[:500]))
        avisos.registar(c, agora.date(), agora.hour)
    elif rota in ("/api/checkin", "/api/gripe/feito", "/api/gripe/causas", "/api/gripe/acordei"):
        try:
            if rota == "/api/gripe/acordei":
                gripe.acordei(c, str(p.get("hora", "")))
            elif rota == "/api/gripe/causas":
                gripe.causas(c, p.get("causas", []))
                avisos.registar(c, agora.date(), agora.hour)
            elif rota == "/api/gripe/feito":
                gripe.feito(c, str(p.get("id")), bool(p.get("sim")))
            else:
                gripe.registar(c, p)
                if p.get("sintomas") or p.get("febre") not in (None, ""):
                    acao(c, "/api/sintomas", {"lista": p.get("sintomas", []), "febre": p.get("febre"), "nota": p.get("nota", "")})
                if p.get("doente"):
                    acao(c, "/api/doente", {"doente": True, "desde": p.get("desde"), "nota": p.get("nota", "")})
                avisos.registar(c, agora.date(), agora.hour)
        except ValueError as e:
            raise Mau(str(e)) from None
    elif rota == "/api/aviso/visto":
        c.execute("UPDATE avisos SET visto=1 WHERE id=?", (_inteiro(p.get("id"), 1, 10**9, "o aviso"),))
    elif rota == "/api/perfil":
        peso = p.get("peso")
        if peso not in (None, ""):
            peso = str(peso).replace(",", ".")
            if not re.fullmatch(r"\d{2,3}(\.\d+)?", peso) or not 30 <= float(peso) <= 250:
                raise Mau("O peso tem de ficar entre 30 e 250 kg.")
        novo = {k: str(p.get(k, "")).strip()[:400] for k in ("nascimento", "altura", "objetivos", "alergias", "condicoes", "medicacao", "comidas", "acordar")}
        db.guardar(c, "perfil", {k: v for k, v in {**novo, "peso": float(peso) if peso else None}.items() if v})
        _prefs(c, p)
    elif rota == "/api/prefs":
        _prefs(c, p)
    elif rota == "/api/remedio":
        try:
            plano.guardar_remedio(c, p)
        except ValueError as e:
            raise Mau(str(e)) from None
        avisos.registar(c, agora.date(), agora.hour)
    elif rota == "/api/remedio/apagar":
        c.execute("UPDATE remedios SET ativo=0 WHERE id=?", (_inteiro(p.get("id"), 1, 10**9, "o remédio"),))
    elif rota == "/api/refeicao/apagar":
        r = c.execute("SELECT foto,dados FROM refeicoes WHERE id=?", (_inteiro(p.get("id"), 1, 10**9, "a refeição"),)).fetchone()
        if r:
            _tirar_agua(c, r)
        c.execute("DELETE FROM refeicoes WHERE id=?", (p["id"],))
        if r and r["foto"]:
            (config.DADOS / "fotos" / r["foto"]).unlink(missing_ok=True)
    elif rota == "/api/push/apagar":
        db.guardar(c, "push", [s for s in push.inscritos(c) if s["endpoint"] != p.get("endpoint")])
    elif rota == "/api/refeicao/quando":
        return mudar_quando(c, _inteiro(p.get("id"), 1, 10**9, "a refeição"), p.get("quando"), p.get("tipo"))
    elif rota == "/api/refeicao/corrigir":
        r = c.execute("SELECT * FROM refeicoes WHERE id=?", (_inteiro(p.get("id"), 1, 10**9, "a refeição"),)).fetchone()
        if not r:
            raise Mau("Essa refeição já não existe.")
        d = json.loads(r["dados"] or "{}")
        k = _inteiro(p.get("kcal"), 0, 6000, "as calorias")
        d.update(kcal_min=k, kcal_max=k, corrigida=True, nome=str(p.get("nome") or d.get("nome", "Refeição"))[:120])
        c.execute("UPDATE refeicoes SET estado='pronta', dados=? WHERE id=?", (json.dumps(d, ensure_ascii=False), r["id"]))
    else:
        raise KeyError(rota)
    return {"ok": True}


def inscrever(p: dict) -> dict:
    """Só guarda o telemóvel depois de uma notificação de prova sair: senão a app julgava que os avisos chegavam."""
    try:
        novo = push.valida(p.get("inscricao"))
    except ValueError as e:
        raise Mau(str(e)) from None
    if not push.enviar("Notificações ligadas\nOs avisos do Vital chegam aqui.", [novo]):
        raise Mau("A notificação de prova não saiu, por isso nada mudou. Tente outra vez daqui a pouco.")
    with db.abrir() as c:
        db.guardar(c, "push", [s for s in push.inscritos(c) if s["endpoint"] != novo["endpoint"]][-4:] + [novo])
        prefs = dict(db.ler(c, "prefs", {}) or {})
        if p.get("manual"):  # voltar a ligar sozinho não desfaz um «não quero notificações»
            prefs["avisos"] = True
        db.guardar(c, "prefs", prefs)
    return {"ok": True}


def nova_refeicao(corpo: bytes, nota: str, quando: str | None = None, tipo: str | None = None) -> dict:
    if corpo and not corpo.startswith(b"\xff\xd8\xff"):
        raise Mau("A fotografia tem de vir em JPEG.")
    if not corpo and not nota.strip():
        raise Mau("Tire uma fotografia ou escreva o que comeu.")
    try:
        q = diario.momento(quando)
    except ValueError as e:
        raise Mau(str(e)) from None
    nome = None
    if corpo:
        nome = secrets.token_hex(12) + ".jpg"
        pasta = config.DADOS / "fotos"
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / nome).write_bytes(corpo)
    with db.abrir() as c:
        rid = c.execute("INSERT INTO refeicoes(data,quando,foto,nota,estado,dados,tipo) VALUES(?,?,?,?,'a_ver','{}',?)",
                        (q.date().isoformat(), q.isoformat(), nome, nota.strip()[:500],
                         tipo if tipo in diario.TIPOS else diario.tipo_da_hora(q.isoformat()))).lastrowid
    threading.Thread(target=analisar_refeicao, args=(rid,), daemon=True).start()
    return {"id": rid}


def outra_vez(c, rid: int, quando: str | None, tipo: str | None) -> dict:
    """Comeu o mesmo: copia a refeição sem voltar a analisar."""
    r = c.execute("SELECT * FROM refeicoes WHERE id=? AND estado='pronta'", (rid,)).fetchone()
    if not r:
        raise Mau("Essa refeição já não existe.")
    try:
        q = diario.momento(quando)
    except ValueError as e:
        raise Mau(str(e)) from None
    foto = None
    if r["foto"] and (config.DADOS / "fotos" / r["foto"]).exists():
        foto = secrets.token_hex(12) + ".jpg"
        (config.DADOS / "fotos" / foto).write_bytes((config.DADOS / "fotos" / r["foto"]).read_bytes())
    d = json.loads(r["dados"] or "{}")
    d.pop("agua_id", None)  # a água é da outra vez: a cópia não a apaga nem a muda de dia
    d.pop("agua_ml", None)
    nid = c.execute("INSERT INTO refeicoes(data,quando,foto,nota,estado,dados,tipo) VALUES(?,?,?,?,'pronta',?,?)",
                    (q.date().isoformat(), q.isoformat(), foto, r["nota"], json.dumps(d, ensure_ascii=False),
                     tipo if tipo in diario.TIPOS else diario.tipo_da_hora(q.isoformat()))).lastrowid
    return {"id": nid}


TIPOS = ((b"\xff\xd8\xff", "image/jpeg", "jpg"), (b"\x89PNG\r\n", "image/png", "png"), (b"%PDF-", "application/pdf", "pdf"))
MAX_PDF, MAX_TEXTO = 8 * 1024 * 1024, 200 * 1024


def novo_anexo(corpo: bytes, nome: str) -> dict:
    """O tipo vê-se pelos primeiros bytes, nunca pelo nome que vem de fora."""
    for marca, tipo, ext in TIPOS:
        if corpo.startswith(marca):
            break
    else:
        try:
            corpo.decode("utf-8")
        except UnicodeDecodeError:
            raise Mau("Só aceito fotografias, PDF e ficheiros de texto.") from None
        tipo, ext = "text/plain", "txt"
        if not corpo or len(corpo) > MAX_TEXTO or b"\0" in corpo:
            raise Mau("Só aceito fotografias, PDF e ficheiros de texto até 200 KB.")
    if tipo == "application/pdf" and len(corpo) > MAX_PDF:
        raise Mau("O PDF tem de ter menos de 8 MB.")
    nome = re.sub(r"[^\w .()-]", "_", nome).strip()[:80] or "ficheiro." + ext
    ficheiro = secrets.token_hex(12) + "." + ext
    pasta = config.DADOS / "anexos"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / ficheiro).write_bytes(corpo)
    with db.abrir() as c:
        rid = c.execute("INSERT INTO anexos(quando,conversa,nome,tipo,ficheiro) VALUES(?,NULL,?,?,?)",
                        (config.agora().isoformat(), nome, tipo, ficheiro)).lastrowid
    return {"id": rid, "nome": nome, "tipo": tipo}


# ------------------------------------------------------------------ HTTP
class Pedido(BaseHTTPRequestHandler):
    server_version, sys_version = "Vital", ""

    def log_message(self, *a):  # os endereços podem levar códigos da Google
        return

    def _enviar(self, codigo: int, corpo: bytes, tipo: str, extra: dict | None = None):
        self.send_response(codigo)
        # no telemóvel, comprimido abre muito mais depressa
        if len(corpo) > 1400 and tipo.startswith(("text/", "application/json", "image/svg")) and "gzip" in (self.headers.get("Accept-Encoding") or ""):
            corpo = gzip.compress(corpo, 6)
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        cab = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY",
               "Content-Security-Policy": "default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"}
        for k, v in {**cab, **(extra or {})}.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corpo)

    def _json(self, codigo: int, d):
        self._enviar(codigo, json.dumps(d, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def _dono(self) -> bool:
        # O Tailscale escreve este cabeçalho e apaga qualquer um que venha de fora.
        quem = self.headers.get("Tailscale-User-Login", "").strip().lower()
        return bool(config.DONO) and quem == config.DONO or config.LOCAL

    def _tratar(self, fazer):
        try:
            fazer()
        except Mau as e:
            self._json(422, {"erro": str(e)})
        except agentes.Indisponivel as e:
            self._json(503, {"erro": str(e)})
        except google.PrecisaLigar as e:
            self._json(409, {"erro": str(e)})
        except KeyError as e:
            self._json(404, {"erro": f"Não existe: {e}"})
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:  # noqa: BLE001
            log.exception("pedido falhou")
            self._json(500, {"erro": "Algo falhou no servidor. Tente outra vez."})

    def do_GET(self):  # noqa: N802
        self._tratar(self._get)

    do_HEAD = do_GET

    def _get(self):
        u = urllib.parse.urlsplit(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        rota, ex = u.path, self.headers.get("X-Vital-Exemplo") == "1"
        if rota == "/saude":
            return self._json(200, {"ok": True})
        if not self._dono():
            return self._enviar(403, "Esta aplicação é privada.".encode(), "text/plain; charset=utf-8")
        if rota == "/oauth/volta":
            return self._volta_google(q)
        if not rota.startswith("/api/"):
            return self._ficheiro(rota)
        if rota == "/api/ligacao":
            return self._json(200, google.estado())
        if ex:
            exemplo.garantir()
        with db.abrir(ex) as c:
            if rota == "/api/hoje":
                return self._json(200, {**hoje(c), "ligacao": google.estado(), "exemplo": ex})
            if rota == "/api/recuperacao":
                d, meta = config.hoje(), recuperacao.meta_sono(c)
                r = recuperacao.hoje(c, analise.estado_corpo(c, d), meta)
                return self._json(200, {**r, "historico": recuperacao.historico(c, d, meta, r)})
            if rota == "/api/painel":
                return self._json(200, painel.painel(c))
            if rota == "/api/noite":
                return self._json(200, painel.noite(c, q.get("d")))
            if rota == "/api/tabela":
                return self._json(200, painel.tabela(c, _inteiro(q.get("dias", 30), 7, 180, "o número de dias")))
            if rota == "/api/copia" and not ex:
                return self._copia()
            if rota == "/api/serie":
                return self._json(200, serie(c, q.get("m", ""), _inteiro(q.get("dias", 30), 1, 400, "o número de dias")))
            if rota == "/api/pulso":
                return self._json(200, [dict(r) for r in c.execute("SELECT * FROM pulso ORDER BY hora DESC LIMIT 24")][::-1])
            if rota == "/api/treino":
                return self._json(200, treino(c))
            if rota == "/api/diario":
                return self._json(200, habitos.estado(c, q.get("dia")))
            if rota == "/api/memoria":
                return self._json(200, {"itens": memoria.lista(c), "ligada": (db.ler(c, "prefs", {}) or {}).get("memoria") is not False,
                                        "perfil": db.ler(c, "perfil", {})})
            if rota == "/api/padroes":
                return self._json(200, padroes.painel(c))
            if rota == "/api/semana":
                r = c.execute("SELECT texto,quando FROM textos WHERE tipo='semana' ORDER BY data DESC LIMIT 1").fetchone()
                return self._json(200, {"linhas": semana.comparar(c, config.hoje()), "texto": dict(r) if r else None})
            if rota == "/api/comida":
                return self._json(200, comida(c))
            if rota == "/api/conversa":
                cid = None if q.get("c") is None else _inteiro(q["c"], 0, 10**9, "a conversa")
                return self._json(200, {"equipa": [{k: a[k] for k in ("id", "nome", "papel")} for a in agentes.equipa().values()],
                                        **conversas.abrir(c, cid)})
            if rota == "/api/conversas":
                return self._json(200, conversas.lista(c, str(q.get("q", ""))))
            if rota == "/api/gripe":
                return self._json(200, {**gripe.painel(c), "sintomas": analise.SINTOMAS, "urgentes": analise.URGENTES})
            m = re.fullmatch(r"/api/anexo/(\d+)", rota)
            if m:
                r = c.execute("SELECT * FROM anexos WHERE id=?", (int(m[1]),)).fetchone()
                f = config.DADOS / "anexos" / r["ficheiro"] if r else None
                if f and f.exists():
                    extra = {"Cache-Control": "private, max-age=86400"}
                    if not r["tipo"].startswith("image/"):
                        extra["Content-Disposition"] = "attachment"
                    return self._enviar(200, f.read_bytes(), r["tipo"], extra)
            if rota == "/api/equipa":
                return self._json(200, {"agentes": list(agentes.equipa().values()), "skills": agentes.skills()})
            if rota == "/api/definicoes":
                return self._json(200, {"sync": db.ler(c, "sync_ok"), "sync_erros": db.ler(c, "sync_erros", {}),
                                        "aparelho": db.ler(c, "aparelho"), "perfil": db.ler(c, "perfil", {}), "prefs": db.ler(c, "prefs", {}), "ligacao": google.estado(),
                                        "sintomas": analise.SINTOMAS, "urgentes": analise.URGENTES, "linguas": traducao.LINGUAS, "versao": VERSAO,
                                        "push": {"chave": push.chave_publica(), "ativos": [s["endpoint"] for s in push.inscritos(c)]}})
            if rota == "/api/versao":
                return self._json(200, {"versao": VERSAO, "lingua": (db.ler(c, "prefs", {}) or {}).get("lingua", "pt")})
            m = re.fullmatch(r"/api/foto/(\d+)", rota)
            if m:
                r = c.execute("SELECT foto FROM refeicoes WHERE id=?", (int(m[1]),)).fetchone()
                f = config.DADOS / "fotos" / r["foto"] if r and r["foto"] else None
                if f and f.exists():
                    return self._enviar(200, f.read_bytes(), "image/jpeg", {"Cache-Control": "private, max-age=86400"})
        raise KeyError(rota)

    def _copia(self):
        """Tudo para guardar fora do servidor: base, fotografias e ficheiros. Sem os segredos da Google, que estão noutro sítio."""
        with tempfile.TemporaryDirectory() as pasta:
            f = Path(pasta) / "vital.db"
            db.copiar(f)
            z = io.BytesIO()
            with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as arq:
                arq.write(f, "vital.db")
                for sub in ("fotos", "anexos", "agentes", "skills"):
                    for x in (config.DADOS / sub).glob("*"):
                        arq.write(x, f"{sub}/{x.name}")
        self._enviar(200, z.getvalue(), "application/zip", {"Content-Disposition": f'attachment; filename="vital-{config.hoje().isoformat()}.zip"'})

    def _ficheiro(self, rota: str):
        f = (WEB / (rota.lstrip("/") or "index.html")).resolve()
        if not f.is_relative_to(WEB.resolve()) or not f.is_file():
            raise KeyError(rota)
        tipo = {".js": "text/javascript", ".webmanifest": "application/manifest+json", ".svg": "image/svg+xml"}.get(
            f.suffix, mimetypes.guess_type(f.name)[0] or "application/octet-stream")
        dados = f.read_bytes()
        if f.name == "index.html":
            dados = dados.replace(b"__VERSAO__", VERSAO.encode())
        self._enviar(200, dados, tipo + ("; charset=utf-8" if tipo.startswith("text/") else ""), {"Cache-Control": "no-cache"})

    def _volta_google(self, q: dict):
        destino = "/?ligada=1"
        try:
            if q.get("error"):
                raise google.Erro("A Google não autorizou: " + q["error"][:80])
            google.concluir(q.get("code", ""), q.get("state", ""))
            threading.Thread(target=relogio.volta, daemon=True).start()
        except google.Erro as e:
            log.warning("ligação google: %s", str(e)[:300])
            destino = "/?" + urllib.parse.urlencode({"falhou": str(e)[:200] if not str(e).startswith("{") else "A Google recusou. Confirme o ID e o segredo."})
        self._enviar(302, b"", "text/plain", {"Location": destino})

    def do_POST(self):  # noqa: N802
        self._tratar(self._post)

    def _post(self):
        rota, ex = urllib.parse.urlsplit(self.path).path, self.headers.get("X-Vital-Exemplo") == "1"
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_CORPO:
            self.close_connection = True
            raise Mau("O ficheiro é grande demais.")
        corpo = self.rfile.read(n)
        # O cabeçalho próprio impede que outro site faça pedidos em nome dele.
        if not self._dono() or self.headers.get("X-Vital") != "1":
            return self._json(403, {"erro": "Sem acesso."})
        if ex and rota in ("/api/refeicao", "/api/perguntar", "/api/anexo", "/api/plano/gerar", "/api/sincronizar", "/api/ligar",
                            "/api/equipa/agente", "/api/equipa/skill", "/api/equipa/repor",
                            "/api/perguntar/repetir", "/api/refeicao/outra_vez", "/api/refeicao/quando", "/api/push", "/api/push/apagar", "/api/conversa/nome", "/api/conversa/apagar"):
            raise Mau("Isto só funciona com os seus dados. Saia dos dados de exemplo.")
        if rota == "/api/refeicao":
            return self._json(201, nova_refeicao(corpo, urllib.parse.unquote(self.headers.get("X-Nota", "")), self.headers.get("X-Quando"),
                                                  urllib.parse.unquote(self.headers.get("X-Tipo", ""))))
        if rota == "/api/anexo":
            return self._json(201, novo_anexo(corpo, urllib.parse.unquote(self.headers.get("X-Nome", ""))))
        p = self._corpo(corpo)
        if rota == "/api/push":
            return self._json(200, inscrever(p))
        if rota == "/api/plano/gerar":
            with db.abrir() as c:
                try:
                    plano.gerar(c, gripe.estado(c), (db.ler(c, "prefs", {}) or {}).get("lingua", "pt"))
                except agentes.Indisponivel as e:
                    raise Mau(str(e)) from None
            return self._json(200, {"ok": True})
        if rota == "/api/traduzir":
            with db.abrir() as c:
                try:
                    return self._json(200, traducao.traduzir(c, p.get("textos", []), (db.ler(c, "prefs", {}) or {}).get("lingua", "pt")))
                except agentes.Indisponivel:
                    return self._json(200, {})
        if rota == "/api/ligar":
            if p.get("id") or p.get("segredo"):
                try:
                    google.guardar_cliente(str(p.get("id", "")), str(p.get("segredo", "")))
                except ValueError as e:
                    raise Mau(str(e)) from None
            return self._json(200, {"ir": google.endereco_entrada()})
        if rota == "/api/sincronizar":
            if not p.get("rapido"):
                return self._json(200, sync.sincronizar())
            with db.abrir() as c:
                ultimo = db.ler(c, "sync_ok")
            # Abrir a app pede dados frescos, mas não mais de uma vez por minuto.
            if not google.estado()["ligado"] or (ultimo and (config.agora() - datetime.fromisoformat(ultimo)).total_seconds() < 60):
                return self._json(200, {"fresco": False})
            return self._json(200, {**sync.sincronizar(rapido=True), "fresco": True})
        if rota.startswith("/api/equipa/"):
            try:
                if rota == "/api/equipa/agente":
                    return self._json(200, {"id": agentes.gravar_agente(p)})
                if rota == "/api/equipa/skill":
                    return self._json(200, {"id": agentes.gravar_skill(p)})
                if rota == "/api/equipa/repor":
                    agentes.repor(str(p.get("tipo")), str(p.get("id")))
                    return self._json(200, {"ok": True})
            except ValueError as e:
                raise Mau(str(e)) from None
            raise KeyError(rota)
        if rota == "/api/perguntar":
            try:
                return self._json(200, conversas.enviar(str(p.get("texto", "")), p.get("agente"), p.get("anexos"), str(p.get("ia", "")),
                                                        p.get("conversa") if isinstance(p.get("conversa"), int) else None, str(p.get("chave", ""))))
            except ValueError as e:
                raise Mau(str(e)) from None
        if rota == "/api/perguntar/repetir":
            conversas.repetir(_inteiro(p.get("id"), 1, 10**9, "a pergunta"))
            return self._json(200, {"ok": True})
        if rota == "/api/refeicao/repetir":
            rid = _inteiro(p.get("id"), 1, 10**9, "a refeição")
            with db.abrir() as c:
                c.execute("UPDATE refeicoes SET estado='a_ver' WHERE id=?", (rid,))
            threading.Thread(target=analisar_refeicao, args=(rid,), daemon=True).start()
            return self._json(200, {"ok": True})
        if rota == "/api/exemplo":
            exemplo.criar("alerta" if p.get("cenario") == "alerta" else "bem")
            with db.abrir(True) as c:
                avisos.registar(c, config.hoje(), config.agora().hour)
            return self._json(200, {"ok": True})
        with db.abrir(ex) as c:
            r = acao(c, rota, p)
        if rota in ("/api/sintomas", "/api/checkin") and not ex:
            with db.abrir() as c:
                avisos.entregar(c, config.hoje(), config.agora().hour)
        return self._json(200, r)

    @staticmethod
    def _corpo(corpo: bytes) -> dict:
        try:
            d = json.loads(corpo or b"{}")
        except ValueError:
            raise Mau("Pedido mal formado.") from None
        if not isinstance(d, dict):
            raise Mau("Pedido mal formado.")
        return d


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    with db.abrir() as c:  # análises interrompidas por um reinício
        c.execute("UPDATE refeicoes SET estado='falhou', dados='{\"erro\":\"A análise foi interrompida.\"}' WHERE estado='a_ver'")
    conversas.retomar()
    relogio.arrancar()
    s = ThreadingHTTPServer(("127.0.0.1", config.PORTA), Pedido)
    log.info("Vital em %s (porta %s)", config.URL, config.PORTA)
    s.serve_forever()
