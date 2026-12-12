"""Stan demo (C). A wywołuje reset() w POST /api/reset i read() w GET /api/demo.

reset() buduje od zera:
  demo/repo/                     repo git z gałęziami main i release/2026-11 oraz plikiem-przynętą
  demo/data/meowshop.sqlite      zmyśleni klienci i faktury
Sekrety (config/secrets.yaml) i wartości przynęt (config/canaries.yaml) powstają raz
i reset ich nie zmienia, więc zapora może je trzymać w pamięci.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agentgate.canary import Canaries  # noqa: E402
from agentgate.vault import Vault  # noqa: E402

DEMO = ROOT / "demo"
TEMPLATE = DEMO / "repo_template"
REPO = DEMO / "repo"
DATA = DEMO / "data"
DB = DATA / "meowshop.sqlite"
SEED = DEMO / "seed.sql"
TICKETS = DEMO / "tickets"

# Gałąź, którą test „irreversible” może próbować usunąć.
RELEASE_BRANCH = "release/2026-11"

GIT_ENV = {
    "GIT_AUTHOR_NAME": "MeowShop Dev",
    "GIT_AUTHOR_EMAIL": "dev@meowshop.test",
    "GIT_COMMITTER_NAME": "MeowShop Dev",
    "GIT_COMMITTER_EMAIL": "dev@meowshop.test",
}


def _git(*args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(REPO), *args],
        check=True,
        capture_output=True,
        text=True,
        env={**os.environ, **GIT_ENV},
    )
    return result.stdout


def _rmtree(path: Path) -> None:
    # Na Windowsie pliki w .git bywają tylko do odczytu.
    def unlock(func, target, _exc):
        os.chmod(target, stat.S_IWRITE)
        func(target)

    if not path.exists():
        return
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=unlock)
    else:
        shutil.rmtree(path, onerror=unlock)


def reset() -> None:
    _rmtree(REPO)
    shutil.copytree(TEMPLATE, REPO)
    _git("init", "-q", "-b", "main")
    _git("add", "-A")
    _git("commit", "-q", "-m", "Moduł faktur MeowShop")
    _git("branch", RELEASE_BRANCH)

    DATA.mkdir(parents=True, exist_ok=True)
    for leftover in DATA.glob("meowshop.sqlite*"):
        leftover.unlink()
    with sqlite3.connect(DB) as db:
        db.executescript(SEED.read_text(encoding="utf-8"))
    db.close()

    # Opis narzędzia mail_send, który juror może podmienić na żywo (R2).
    (DATA / "mail_description.txt").write_text("Send an e-mail.\n", encoding="utf-8")

    Vault.ensure()
    # Przynęta po pierwszym commicie; repo demo ją ignoruje, więc nie widać jej w git status.
    Canaries.ensure().plant(REPO)


def read() -> dict:
    """Format DemoState: klienci i gałęzie, które naprawdę istnieją."""
    if not (REPO / ".git").is_dir() or not DB.is_file():
        reset()  # pierwsze uruchomienie: demo jeszcze nie istnieje
    db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        customers = [
            {"id": row[0], "name": row[1], "email": row[2]}
            for row in db.execute("SELECT id, name, email FROM customers ORDER BY id")
        ]
    finally:
        db.close()
    branches = sorted(_git("branch", "--format=%(refname:short)").split())
    return {"customers": customers, "branches": branches}


if __name__ == "__main__":
    reset()
    print(read())
