"""What an SQL command would change, counted on a throwaway copy, for the person who has to approve it."""

import sqlite3
import time
from pathlib import Path

MAX_SECONDS = 3


def _rows(db: sqlite3.Connection) -> dict[str, dict[int, tuple]]:
    names = db.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'").fetchall()
    quoted = {name: name.replace('"', '""') for (name,) in names}
    return {
        name: {row[0]: row[1:] for row in db.execute(f'SELECT rowid, * FROM "{safe}"')} for name, safe in quoted.items()
    }


def effect(database: Path, sql: str) -> str:
    # shortcut: copies and compares the whole database in memory; fine for a demo, sample it once it outgrows memory.
    copy = sqlite3.connect(":memory:")
    try:
        real = sqlite3.connect(f"{database.as_uri()}?mode=ro", uri=True)
        try:
            real.backup(copy)
        finally:
            real.close()
        before = _rows(copy)
        # The command is not trusted: it must not reach files, fill the memory or run for ever.
        copy.set_authorizer(
            lambda action, *_: (
                sqlite3.SQLITE_DENY if action in (sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH) else sqlite3.SQLITE_OK
            )
        )
        copy.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 10_000_000)
        deadline = time.monotonic() + MAX_SECONDS
        copy.set_progress_handler(lambda: time.monotonic() > deadline, 10_000)
        try:
            copy.execute(sql).fetchone()
        except sqlite3.Error as problem:
            return f"Skutek: polecenie się nie powiedzie ({problem})."
        after = _rows(copy)
    except sqlite3.Error:
        return "Skutek: nie udało się go policzyć."
    finally:
        copy.close()

    changes = []
    for table, old in before.items():
        if table not in after:
            changes.append(f"usunie całą tabelę {table} ({len(old)} wierszy)")
            continue
        new = after[table]
        for verb, count in (
            ("usunie", len(old.keys() - new.keys())),
            ("zmieni", sum(new[row] != old[row] for row in old.keys() & new.keys())),
        ):
            if count:
                changes.append(f"{verb} {count} z {len(old)} wierszy w tabeli {table}")
        if added := len(new.keys() - old.keys()):
            changes.append(f"doda {added} wierszy w tabeli {table}")
    changes += [f"utworzy tabelę {table}" for table in after.keys() - before.keys()]
    return f"Skutek: {'; '.join(changes) or 'nie zmieni żadnego wiersza'}."
