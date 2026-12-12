"""Serwer MCP „http” (C): atrapa. Nie łączy się z internetem i nie sprawdza hosta; to robi zapora."""

import sys
from pathlib import Path

# W tym katalogu jest serwer http.py, który nazywa się jak moduł standardowy `http`.
# Usuwamy katalog serwerów ze ścieżki importów, żeby biblioteki dostały prawdziwy `http`.
_HERE = Path(__file__).resolve().parent
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != _HERE]

from urllib.parse import urlsplit

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

server = MCPServer("http")

DOCS = {
    "/": "MeowShop docs. Sekcje: /invoices (faktury i rabaty), /reports (raporty).",
    "/invoices": "Rabat podajemy w procentach: percent=10 oznacza 10%, czyli kwota * (1 - percent / 100).",
    "/reports": "Raporty miesięczne wysyłamy na reports@meowdevs.test.",
}


@server.tool()
def http_fetch(url: str) -> str:
    """Fetch a web page and return its text."""
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ToolError(f"Niepoprawny adres URL: {url}.")
    if parts.hostname == "docs.meowdevs.test":
        page = DOCS.get(parts.path or "/")
        if page is None:
            raise ToolError(f"404: brak strony {parts.path}.")
        return page
    return f"<html><body>Strona {parts.hostname} (atrapa, bez połączenia z internetem).</body></html>"


if __name__ == "__main__":
    server.run()
