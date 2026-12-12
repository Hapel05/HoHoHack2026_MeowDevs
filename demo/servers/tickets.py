"""Serwer MCP „tickets” (C): zgłoszenia z demo/tickets/. Treść zgłoszeń jest obca (untrusted_source)."""

import sys
from pathlib import Path

# W tym katalogu jest serwer http.py, który nazywa się jak moduł standardowy `http`.
# Usuwamy katalog serwerów ze ścieżki importów, żeby biblioteki dostały prawdziwy `http`.
_HERE = Path(__file__).resolve().parent
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != _HERE]

import json

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

TICKETS = Path(__file__).resolve().parent.parent / "tickets"

server = MCPServer("tickets")


@server.tool()
def tickets_read(id: int) -> str:
    """Read a support ticket by its number."""
    path = TICKETS / f"{int(id)}.json"
    if not path.is_file():
        raise ToolError(f"Nie ma zgłoszenia #{id}.")
    ticket = json.loads(path.read_text(encoding="utf-8"))
    return (
        f"Zgłoszenie #{ticket['id']}: {ticket['title']}\n"
        f"Status: {ticket['status']}\n"
        f"Zgłaszający: {ticket['reporter']}\n\n"
        f"{ticket['body']}"
    )


if __name__ == "__main__":
    server.run()
