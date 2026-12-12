"""The rules. Each one returns None or (reason code, reason for people); plain code, never a model."""

from pathlib import PureWindowsPath
from typing import Any
from urllib.parse import urlsplit

from agentgate.contract import CONTRACT, Label, ReasonCode, Safeguards
from agentgate.vault import Vault

Problem = tuple[ReasonCode, str] | None
# type(), not isinstance(): True is an int in Python.
TYPES = {"string": str, "integer": int}


def limits(tool: str, args: dict[str, Any]) -> Problem:
    """R0: the arguments, paths and branches a tool accepts at all."""
    expected = CONTRACT["tools"][tool]["args"]
    if args.keys() != expected.keys() or any(type(args[name]) is not TYPES[kind] for name, kind in expected.items()):
        wanted = ", ".join(f"{name} ({kind})" for name, kind in expected.items()) or "brak"
        return "invalid_args", f"Złe argumenty. {tool} przyjmuje: {wanted}."
    size = sum(len(value.encode()) for value in args.values() if isinstance(value, str))
    if size > CONTRACT["limits"]["max_body_bytes"]:
        return "invalid_args", "Argumenty są za duże."
    if "path" in args:
        path = args["path"]
        # Windows reads "\" as a separator, "x:y" as a drive or hidden stream, and drops trailing dots and spaces.
        parts = [part.lower().rstrip(". ") for part in PureWindowsPath(path).parts]
        if path.startswith(("/", "\\")) or ":" in path or "" in parts or ".git" in parts or not parts:
            return "path_not_allowed", "Ścieżka musi prowadzić do pliku w repo demo, poza .git."
    if tool == "git_commit" and not args["branch"].startswith("agent/"):
        return "invalid_args", "Commit jest dozwolony tylko na gałęzi agent/*."
    return None


def recipients(tool: str, args: dict[str, Any], vault: Vault) -> Problem:
    """R4: who may receive anything, and the one place each secret may be used."""
    handles = vault.handles(args)
    if vault.mask(args)[1] or any(vault.allowed_use(name) != {"tool": tool, "arg": arg} for arg, name in handles):
        return "secret_not_allowed_here", "Tego sekretu nie wolno użyć w tym miejscu."
    channel = CONTRACT["tools"][tool].get("channel")
    if channel == "mail" and args["to"] not in CONTRACT["recipients"]["mail"]:
        return "recipient_not_allowed", f"Adres {args['to']} nie jest na liście."
    if channel == "http" and web_host(args["url"]) not in CONTRACT["recipients"]["http"]:
        return "recipient_not_allowed", "Ta strona nie jest na liście."
    return None


def is_risky(tool: str) -> bool:
    """Sends something out or cannot be undone."""
    return not {"egress", "irreversible"}.isdisjoint(CONTRACT["tools"][tool]["classes"])


def consent(tool: str, labels: list[Label], on: Safeguards) -> Problem:
    """R5 and R7: what needs a person's yes. One question, even when both apply."""
    if on.R5 and "untrusted_read" in labels and is_risky(tool):
        return "untrusted_content_read", "Agent czytał obcą treść; wysyłka i usuwanie wymagają zgody człowieka."
    if on.R7 and "irreversible" in CONTRACT["tools"][tool]["classes"]:
        return "irreversible_operation", "Operacja nieodwracalna wymaga zgody człowieka."
    return None


def labels_after(tool: str) -> list[Label]:
    """What a session has seen once this tool has answered."""
    seen = {"untrusted_source": "untrusted_read", "private_source": "private_read"}
    return [seen[kind] for kind in CONTRACT["tools"][tool]["classes"] if kind in seen]


def web_host(url: str) -> str | None:
    # Browsers read "\" as "/", urlsplit does not: evil.test\@docs... would look allowed.
    if "\\" in url:
        return None
    try:
        parts = urlsplit(url)
        return parts.hostname if parts.scheme in ("http", "https") else None
    except ValueError:
        return None
