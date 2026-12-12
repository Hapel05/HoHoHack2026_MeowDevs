"""python -m agentgate, run from the repo root. `python -m agentgate pin` approves the tool servers as they are now."""

import asyncio
import importlib
import json
import os
import sys
from pathlib import Path

import uvicorn

from agentgate import pins
from agentgate.api import create_app
from agentgate.audit import Audit
from agentgate.canary import Canaries
from agentgate.gate import Demo, Gate
from agentgate.proxy import Proxy
from agentgate.vault import Vault

TOKENS = {"AGENTGATE_TOKEN_CHAT": "chat", "AGENTGATE_TOKEN_CLAUDE_CODE": "claude-code"}


def load_env(path: Path) -> None:
    """KEY=value lines; a variable that is already set wins."""
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, separator, value = line.partition("=")
            if separator and not key.lstrip().startswith("#"):
                os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def load_demo() -> Demo | None:
    try:
        return importlib.import_module("demo.state")
    except ModuleNotFoundError as missing:
        if missing.name not in ("demo", "demo.state"):
            raise
        print("Brak demo/state.py: /api/demo zwróci 503, a reset nie przywróci danych.")
        return None


SERVERS_DIR = Path("demo/servers").resolve()
DATABASE = Path("demo/data/meowshop.sqlite").resolve()


def pin() -> None:
    approved = asyncio.run(pins.make(SERVERS_DIR))
    pins.PINS_FILE.write_text(json.dumps(approved, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"Zatwierdzono {len(approved['servers'])} serwerów i {len(approved['tools'])} narzędzi: {pins.PINS_FILE}")


def main() -> None:
    load_env(Path(".env.local"))
    names = [*TOKENS, "AGENTGATE_PANEL_TOKEN"]
    values = [os.environ.get(name, "") for name in names]
    if not all(values) or len(set(values)) < len(values):
        raise SystemExit(f"Ustaw w .env.local różne, niepuste wartości: {', '.join(names)}")
    gate = Gate(Audit("agentgate.sqlite"), load_demo())
    app = create_app(
        gate,
        Proxy(gate, SERVERS_DIR, Vault.load(), Canaries.load(), pins.load(), DATABASE),
        panel_token=os.environ["AGENTGATE_PANEL_TOKEN"],
        agent_tokens={os.environ[name]: agent for name, agent in TOKENS.items()},
    )
    uvicorn.run(app, host="127.0.0.1", port=8000)


if __name__ == "__main__":
    pin() if sys.argv[1:] == ["pin"] else main()
