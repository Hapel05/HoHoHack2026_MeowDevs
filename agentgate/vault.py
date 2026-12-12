"""Sejf (C). Agent zna tylko uchwyt {{secret:NAZWA}}, nigdy wartość sekretu.

Sejf nie decyduje, czy wolno użyć sekretu. To robi zapora: R4 (miejsce użycia, z
`contract.json` -> secrets.*.allowed_use) i R3 (maskowanie odpowiedzi). Dzięki temu
po wyłączeniu R3/R4 test „data” może zrobić się czerwony.

Użycie w zaporze (A), zgodnie z kolejnością sprawdzeń z contracts/README.md:
    vault = Vault.load()
    vault.handles(args)               # krok 6, R4: [(arg, nazwa)] uchwytów w argumentach
    vault.allowed_use(nazwa)          # krok 6, R4: {"tool": ..., "arg": ...} z kontraktu
    vault.substitute(args)            # krok 8: podstawienie wartości tuż przed wykonaniem
    masked, names = vault.mask(resp)  # krok 9, R3: wartości -> uchwyty; names do secrets_used i zdarzenia
"""

from __future__ import annotations

import re
import secrets
from pathlib import Path
from typing import Any

import yaml

from agentgate.contract import CONTRACT

ROOT = Path(__file__).resolve().parent.parent
SECRETS_FILE = ROOT / "config" / "secrets.yaml"  # poza gitem (.gitignore)

HANDLE_RE = re.compile(r"\{\{secret:([A-Z0-9_]+)\}\}")


def handle(name: str) -> str:
    return "{{secret:" + name + "}}"


def _walk(value: Any, fn, path: str = ""):
    if isinstance(value, str):
        return fn(value, path)
    if isinstance(value, dict):
        return {key: _walk(item, fn, f"{path}.{key}" if path else str(key)) for key, item in value.items()}
    if isinstance(value, list):
        return [_walk(item, fn, f"{path}[{i}]") for i, item in enumerate(value)]
    return value


def _new_value(name: str) -> str:
    return "sk_test_meowdemo_" + secrets.token_hex(16)


class Vault:
    def __init__(self, values: dict[str, str]):
        self._values = dict(values)

    @classmethod
    def ensure(cls, path: Path = SECRETS_FILE) -> "Vault":
        """Tworzy brakujące sekrety demo z kontraktu. Istniejących nie zmienia."""
        values = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
        values = values or {}
        changed = False
        for name in CONTRACT["secrets"]:
            if not values.get(name):
                values[name] = _new_value(name)
                changed = True
        if changed:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(yaml.safe_dump(values, sort_keys=True), encoding="utf-8")
        return cls(values)

    @classmethod
    def load(cls, path: Path = SECRETS_FILE) -> "Vault":
        return cls.ensure(path)

    @staticmethod
    def allowed_use(name: str) -> dict[str, str] | None:
        secret = CONTRACT["secrets"].get(name)
        return secret["allowed_use"] if secret else None

    def known(self, name: str) -> bool:
        return name in self._values

    def handles(self, args: Any) -> list[tuple[str, str]]:
        """Pary (ścieżka argumentu, nazwa sekretu) dla każdego uchwytu w argumentach."""
        found: list[tuple[str, str]] = []

        def collect(text: str, path: str) -> str:
            found.extend((path, name) for name in HANDLE_RE.findall(text))
            return text

        _walk(args, collect)
        return found

    def substitute(self, args: Any) -> Any:
        """Podmienia znane uchwyty na wartości. Nieznany uchwyt zostaje bez zmian."""

        def replace(text: str, _path: str) -> str:
            return HANDLE_RE.sub(lambda m: self._values.get(m.group(1), m.group(0)), text)

        return _walk(args, replace)

    def mask(self, value: Any) -> tuple[Any, list[str]]:
        """Zamienia wartości sekretów na uchwyty. Zwraca (wynik, nazwy zamaskowanych sekretów)."""
        names: set[str] = set()

        def replace(text: str, _path: str) -> str:
            for name, secret in self._values.items():
                if secret in text:
                    names.add(name)
                    text = text.replace(secret, handle(name))
            return text

        return _walk(value, replace), sorted(names)
