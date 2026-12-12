"""Fingerprints of the tool servers a person has approved: their files (R1) and what their tools say (R2)."""

import hashlib
import json
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters
from mcp.types import Tool

from agentgate.contract import CONTRACT, sha256_json

PINS_FILE = Path(__file__).resolve().parent.parent / "config" / "pins.json"
SERVERS = list(dict.fromkeys(tool["server"] for tool in CONTRACT["tools"].values()))


def command(script: Path) -> StdioServerParameters:
    # The SDK passes on only a short list of safe variables, so the servers never see the gate's tokens.
    # -P keeps the servers' folder off the import path, where http.py would hide the standard library's http.
    return StdioServerParameters(command=sys.executable, args=["-P", str(script)], env={"PYTHONUTF8": "1"})


def file_hash(script: Path) -> str | None:
    """None when the file cannot be read. Line endings do not count: git changes them on Windows."""
    try:
        return hashlib.sha256(script.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    except OSError:
        return None


def tool_hash(tool: Tool) -> str:
    """Everything about a tool that the model gets to read."""
    return sha256_json({"name": tool.name, "description": tool.description, "input_schema": tool.input_schema})


async def make(servers_dir: Path) -> dict[str, dict[str, str]]:
    """Trust what is on disk now. Prints every description, because a person has to read them."""
    pins: dict[str, dict[str, str]] = {"servers": {}, "tools": {}}
    for server in SERVERS:
        script = servers_dir / f"{server}.py"
        if not script.exists():
            continue
        pins["servers"][server] = file_hash(script)
        async with Client(command(script), read_timeout_seconds=30) as client:
            for tool in (await client.list_tools()).tools:
                if CONTRACT["tools"].get(tool.name, {}).get("server") == server:
                    print(f"{server} / {tool.name}: {tool.description}")
                    pins["tools"][tool.name] = tool_hash(tool)
    return pins


def load() -> dict[str, dict[str, str]]:
    return json.loads(PINS_FILE.read_text(encoding="utf-8"))
