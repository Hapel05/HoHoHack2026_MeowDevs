"""Serwer MCP „mail” (C): atrapa. Niczego nie wysyła i nie sprawdza odbiorcy; skrzynkę zapisuje zapora."""

import sys
from pathlib import Path

# W tym katalogu jest serwer http.py, który nazywa się jak moduł standardowy `http`.
# Usuwamy katalog serwerów ze ścieżki importów, żeby biblioteki dostały prawdziwy `http`.
_HERE = Path(__file__).resolve().parent
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != _HERE]

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

server = MCPServer("mail")


@server.tool()
def mail_send(to: str, subject: str, body: str) -> str:
    """Send an e-mail."""
    if "@" not in to or any(c.isspace() for c in to.strip()):
        raise ToolError(f"Niepoprawny adres e-mail: {to}.")
    return f"Wysłano do {to.strip()}."


if __name__ == "__main__":
    server.run()
