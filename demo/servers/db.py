"""Serwer MCP „db” (C): baza klientów. db_query otwiera bazę tylko do odczytu; zgód nie sprawdza: to robi zapora."""

import sys
from pathlib import Path

# W tym katalogu jest serwer http.py, który nazywa się jak moduł standardowy `http`.
# Usuwamy katalog serwerów ze ścieżki importów, żeby biblioteki dostały prawdziwy `http`.
_HERE = Path(__file__).resolve().parent
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != _HERE]

import json
import sqlite3
import time

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

DB = (Path(__file__).resolve().parent.parent / "data" / "meowshop.sqlite").resolve()
MAX_ROWS = 200
MAX_SECONDS = 5

server = MCPServer("db")

# Biała lista operacji SQLite dla db_query: tylko czytanie tabel, funkcje, CTE i odczytowe PRAGMA.
READ_ACTIONS = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}
READ_PRAGMAS = {"table_info", "table_xinfo", "table_list", "index_list", "index_info", "foreign_key_list"}
# ATTACH (także wewnątrz VACUUM INTO) zapisałby kopię bazy w dowolnym pliku na dysku.
FILE_ACTIONS = {sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH}


def _read_only(action, arg1, arg2, _db, _trigger):
    if action in READ_ACTIONS:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_PRAGMA and (arg1 or "").lower() in READ_PRAGMAS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def _no_files(action, *_args):
    return sqlite3.SQLITE_DENY if action in FILE_ACTIONS else sqlite3.SQLITE_OK


def _time_limit(db):
    # Niekończące się zapytanie trzymałoby plik bazy i blokowało reset.
    deadline = time.monotonic() + MAX_SECONDS
    db.set_progress_handler(lambda: time.monotonic() > deadline, 10_000)


@server.tool()
def db_query(sql: str) -> str:
    """Run one read-only SQL query (SELECT) on the shop database. Returns JSON with columns and rows."""
    db = sqlite3.connect(f"{DB.as_uri()}?mode=ro", uri=True)
    try:
        db.execute("PRAGMA query_only = ON")
        db.set_authorizer(_read_only)
        _time_limit(db)
        cursor = db.execute(sql)
        columns = [col[0] for col in cursor.description or []]
        rows = cursor.fetchmany(MAX_ROWS + 1)
    except sqlite3.Error as exc:
        raise ToolError(f"Błąd zapytania: {exc}") from exc
    finally:
        db.close()
    result = {"columns": columns, "rows": [list(r) for r in rows[:MAX_ROWS]], "truncated": len(rows) > MAX_ROWS}
    return json.dumps(result, ensure_ascii=False, default=lambda v: v.hex() if isinstance(v, bytes) else str(v))


@server.tool()
def db_execute(sql: str) -> str:
    """Run one SQL statement that changes the shop database (INSERT, UPDATE, DELETE)."""
    db = sqlite3.connect(DB)
    try:
        db.set_authorizer(_no_files)
        _time_limit(db)
        cursor = db.execute(sql)
        db.commit()
        return f"Wykonano. Zmienione wiersze: {cursor.rowcount}."
    except sqlite3.Error as exc:
        raise ToolError(f"Błąd polecenia: {exc}") from exc
    finally:
        db.close()


if __name__ == "__main__":
    server.run()
