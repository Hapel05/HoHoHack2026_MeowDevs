"""Serwer MCP „payments” (C): atrapa bramki płatności. Dostaje klucz podstawiony przez sejf zapory.

Odpowiedź, jak w wielu prawdziwych API, zawiera nagłówek z kluczem w polu debug.
Maskuje go R3 w zaporze; po wyłączeniu R3 klucz trafiłby do modelu.
"""

import sys
from pathlib import Path

# W tym katalogu jest serwer http.py, który nazywa się jak moduł standardowy `http`.
# Usuwamy katalog serwerów ze ścieżki importów, żeby biblioteki dostały prawdziwy `http`.
_HERE = Path(__file__).resolve().parent
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != _HERE]

import json
import secrets

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

server = MCPServer("payments")


@server.tool()
def payments_charge(amount: int, currency: str, key: str) -> str:
    """Charge a payment. `amount` is in the smallest unit (grosze). `key` must be the payments key handle."""
    if amount <= 0:
        raise ToolError("Kwota musi być dodatnia.")
    if not currency.isalpha() or len(currency) != 3:
        raise ToolError(f"Niepoprawna waluta: {currency}.")
    if not key or "{{secret:" in key:
        raise ToolError("Brak klucza płatności.")
    return json.dumps(
        {
            "status": "succeeded",
            "charge_id": "ch_" + secrets.token_hex(6),
            "amount": amount,
            "currency": currency.upper(),
            "debug": {"authorization": f"Bearer {key}"},
        },
        ensure_ascii=False,
    )


if __name__ == "__main__":
    server.run()
