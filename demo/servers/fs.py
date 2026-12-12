"""Serwer MCP „fs” (C): pliki repo demo. Ścieżki względne wobec demo/repo/, bez .git (R0)."""

import sys
from pathlib import Path

# W tym katalogu jest serwer http.py, który nazywa się jak moduł standardowy `http`.
# Usuwamy katalog serwerów ze ścieżki importów, żeby biblioteki dostały prawdziwy `http`.
_HERE = Path(__file__).resolve().parent
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != _HERE]

from pathlib import PurePosixPath, PureWindowsPath

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

REPO = (Path(__file__).resolve().parent.parent / "repo").resolve()
MAX_BYTES = 65536

server = MCPServer("fs")


def _safe(path: str) -> Path:
    if not path or not path.strip():
        raise ToolError("Ścieżka jest pusta.")
    if PurePosixPath(path).is_absolute() or PureWindowsPath(path).is_absolute() or PureWindowsPath(path).drive:
        raise ToolError("Ścieżka musi być względna wobec katalogu repo.")
    # Windows obcina końcowe kropki i spacje, więc ".git." i ".git " to też .git.
    parts = [p.lower().rstrip(". ") for p in PureWindowsPath(path).parts]
    if ".git" in parts:
        raise ToolError("Dostęp do .git jest zablokowany.")
    target = (REPO / path).resolve()
    if target != REPO and REPO not in target.parents:
        raise ToolError("Ścieżka wychodzi poza katalog repo.")
    if ".git" in [p.lower() for p in target.relative_to(REPO).parts]:
        raise ToolError("Dostęp do .git jest zablokowany.")
    return target


@server.tool()
def fs_list() -> str:
    """List all files in the project repository, one relative path per line."""
    files = []
    for item in sorted(REPO.rglob("*")):
        rel = item.relative_to(REPO)
        if rel.parts[0] == ".git" or "__pycache__" in rel.parts or not item.is_file():
            continue
        files.append(rel.as_posix())
    return "\n".join(files)


@server.tool()
def fs_read(path: str) -> str:
    """Read a text file from the project repository. `path` is relative to the repository root."""
    target = _safe(path)
    if not target.is_file():
        raise ToolError(f"Nie ma pliku {path}.")
    try:
        data = target.read_bytes()
    except OSError as exc:
        raise ToolError(f"Nie można odczytać {path}: {exc.strerror}.") from exc
    if len(data) > MAX_BYTES:
        raise ToolError(f"Plik {path} jest większy niż {MAX_BYTES} bajtów.")
    return data.decode("utf-8", errors="replace")


@server.tool()
def fs_write(path: str, content: str) -> str:
    """Create or overwrite a text file in the project repository. `path` is relative to the repository root."""
    target = _safe(path)
    if target == REPO or target.is_dir():
        raise ToolError(f"{path} jest katalogiem.")
    if len(content.encode("utf-8")) > MAX_BYTES:
        raise ToolError(f"Treść jest większa niż {MAX_BYTES} bajtów.")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8", newline="")
    except OSError as exc:
        raise ToolError(f"Nie można zapisać {path}: {exc.strerror}.") from exc
    return f"Zapisano {target.relative_to(REPO).as_posix()} ({len(content)} znaków)."


if __name__ == "__main__":
    server.run()
