"""Base de dados: um ficheiro SQLite. Os dados de exemplo vivem noutro ficheiro e nunca se misturam."""
from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from . import config

ESQUEMA = """
CREATE TABLE IF NOT EXISTS dias(data TEXT, metrica TEXT, valor REAL, PRIMARY KEY(data, metrica));
CREATE TABLE IF NOT EXISTS sonos(id TEXT PRIMARY KEY, data TEXT, inicio TEXT, fim TEXT, principal INTEGER, dados TEXT);
CREATE TABLE IF NOT EXISTS treinos(id TEXT PRIMARY KEY, data TEXT, inicio TEXT, dados TEXT);
CREATE TABLE IF NOT EXISTS pulso(hora TEXT PRIMARY KEY, minimo REAL, media REAL, maximo REAL);
CREATE TABLE IF NOT EXISTS pulso_fino(hora TEXT PRIMARY KEY, minimo REAL, media REAL, maximo REAL);
CREATE TABLE IF NOT EXISTS ritmo(id TEXT PRIMARY KEY, data TEXT);
CREATE TABLE IF NOT EXISTS refeicoes(id INTEGER PRIMARY KEY, data TEXT, quando TEXT, foto TEXT, nota TEXT,
  estado TEXT, dados TEXT);
CREATE TABLE IF NOT EXISTS agua(id INTEGER PRIMARY KEY, data TEXT, quando TEXT, ml INTEGER);
CREATE TABLE IF NOT EXISTS doenca(id INTEGER PRIMARY KEY, inicio TEXT, fim TEXT, nota TEXT);
CREATE TABLE IF NOT EXISTS sintomas(id INTEGER PRIMARY KEY, data TEXT, quando TEXT, lista TEXT, febre REAL, nota TEXT);
CREATE TABLE IF NOT EXISTS avisos(id INTEGER PRIMARY KEY, chave TEXT UNIQUE, data TEXT, quando TEXT, nivel TEXT,
  titulo TEXT, texto TEXT, porque TEXT, visto INTEGER DEFAULT 0, enviado INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS textos(data TEXT, tipo TEXT, quando TEXT, texto TEXT, PRIMARY KEY(data, tipo));
CREATE TABLE IF NOT EXISTS conversa(id INTEGER PRIMARY KEY, quando TEXT, quem TEXT, texto TEXT);
CREATE TABLE IF NOT EXISTS conversas(id INTEGER PRIMARY KEY, titulo TEXT, criada TEXT, mexida TEXT);
CREATE TABLE IF NOT EXISTS checkin(data TEXT PRIMARY KEY, quando TEXT, dados TEXT);
CREATE TABLE IF NOT EXISTS anexos(id INTEGER PRIMARY KEY, quando TEXT, conversa INTEGER, nome TEXT, tipo TEXT, ficheiro TEXT);
CREATE TABLE IF NOT EXISTS remedios(id INTEGER PRIMARY KEY, nome TEXT, dose TEXT, horas TEXT, ate TEXT, ativo INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS tomas(data TEXT, remedio INTEGER, hora TEXT, quando TEXT, PRIMARY KEY(data, remedio, hora));
CREATE TABLE IF NOT EXISTS traducoes(lingua TEXT, origem TEXT, destino TEXT, PRIMARY KEY(lingua, origem));
CREATE TABLE IF NOT EXISTS estado(chave TEXT PRIMARY KEY, valor TEXT);
CREATE TABLE IF NOT EXISTS memoria(id INTEGER PRIMARY KEY, texto TEXT, quando TEXT, origem TEXT);
CREATE TABLE IF NOT EXISTS amostras(tipo TEXT, hora TEXT, valor REAL, PRIMARY KEY(tipo, hora));
CREATE INDEX IF NOT EXISTS i_sonos ON sonos(data);
CREATE INDEX IF NOT EXISTS i_treinos ON treinos(data);
"""


def caminho(exemplo: bool = False) -> Path:
    return config.DADOS / ("exemplo.db" if exemplo else "vital.db")


def _migrar(c) -> None:
    """Colunas que as bases antigas não têm. O que já havia na conversa passa a ser a primeira conversa."""
    tem = {r[1] for r in c.execute("PRAGMA table_info(conversa)")}
    if "cid" in tem:
        return
    with c:
        c.execute("BEGIN IMMEDIATE")
        if "cid" in {r[1] for r in c.execute("PRAGMA table_info(conversa)")}:
            return
        for coluna in ("cid INTEGER", "estado TEXT", "fase TEXT", "pedido TEXT", "chave TEXT"):
            c.execute(f"ALTER TABLE conversa ADD COLUMN {coluna}")
        c.execute("ALTER TABLE refeicoes ADD COLUMN tipo TEXT")
        r = c.execute("SELECT MIN(quando) a, MAX(quando) b FROM conversa").fetchone()
        if r["a"]:
            t = c.execute("SELECT texto FROM conversa WHERE quem='eu' ORDER BY id LIMIT 1").fetchone()
            cid = c.execute("INSERT INTO conversas(titulo,criada,mexida) VALUES(?,?,?)",
                            (" ".join((t["texto"] if t else "Conversa").split())[:60], r["a"], r["b"])).lastrowid
            c.execute("UPDATE conversa SET cid=?", (cid,))


@contextmanager
def abrir(exemplo: bool = False) -> Iterator[sqlite3.Connection]:
    f = caminho(exemplo)
    novo = not f.exists()
    f.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(f, timeout=20)
    c.row_factory = sqlite3.Row
    try:
        if novo:
            c.execute("PRAGMA journal_mode=WAL")
            if os.name != "nt":
                f.chmod(0o600)
        c.executescript(ESQUEMA)
        _migrar(c)
        with c:
            yield c
    finally:
        c.close()


def ler(c, chave: str, padrao: Any = None) -> Any:
    r = c.execute("SELECT valor FROM estado WHERE chave=?", (chave,)).fetchone()
    return json.loads(r["valor"]) if r else padrao


def guardar(c, chave: str, valor: Any) -> None:
    c.execute("INSERT INTO estado VALUES(?,?) ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor",
              (chave, json.dumps(valor, ensure_ascii=False)))


def dia(c, data: str, metrica: str, valor: Any) -> None:
    """Um valor em falta não é zero: não se escreve."""
    if valor is None:
        return
    c.execute("INSERT INTO dias VALUES(?,?,?) ON CONFLICT(data,metrica) DO UPDATE SET valor=excluded.valor",
              (data, metrica, float(valor)))


def serie(c, metrica: str, desde: str, ate: str) -> dict[str, float]:
    return {r["data"]: r["valor"] for r in c.execute(
        "SELECT data,valor FROM dias WHERE metrica=? AND data>=? AND data<=? AND valor IS NOT NULL ORDER BY data", (metrica, desde, ate))}


def copiar(destino: Path) -> None:
    """Cópia coerente mesmo com a app a escrever."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    origem, alvo = sqlite3.connect(caminho()), sqlite3.connect(destino)
    try:
        origem.backup(alvo)
    finally:
        origem.close()
        alvo.close()
    if os.name != "nt":
        destino.chmod(0o600)
