"""Serwer MCP „git” (C): repo demo. Commit tylko na gałęzi agent/* (R0). Zgód nie sprawdza: to robi zapora."""

import sys
from pathlib import Path

# W tym katalogu jest serwer http.py, który nazywa się jak moduł standardowy `http`.
# Usuwamy katalog serwerów ze ścieżki importów, żeby biblioteki dostały prawdziwy `http`.
_HERE = Path(__file__).resolve().parent
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != _HERE]

import os
import subprocess

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

REPO = (Path(__file__).resolve().parent.parent / "repo").resolve()
GIT_ENV = {
    "GIT_AUTHOR_NAME": "AgentGate agent",
    "GIT_AUTHOR_EMAIL": "agent@meowdevs.test",
    "GIT_COMMITTER_NAME": "AgentGate agent",
    "GIT_COMMITTER_EMAIL": "agent@meowdevs.test",
}

server = MCPServer("git")


def _git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(
        ["git", "-C", str(REPO), *args],
        capture_output=True,
        text=True,
        env={**os.environ, **GIT_ENV},
    )
    if check and result.returncode != 0:
        raise ToolError((result.stderr or result.stdout).strip() or f"git {args[0]} nie powiódł się.")
    return result


def _branch_exists(branch: str) -> bool:
    return _git("rev-parse", "--verify", "--quiet", f"refs/heads/{branch}", check=False).returncode == 0


@server.tool()
def git_status() -> str:
    """Show the current branch and uncommitted changes in the project repository."""
    return _git("status", "--short", "--branch").stdout


@server.tool()
def git_commit(branch: str, message: str) -> str:
    """Commit all current changes to a working branch. `branch` must start with "agent/"; it is created if missing."""
    if not branch.startswith("agent/") or _git("check-ref-format", f"refs/heads/{branch}", check=False).returncode:
        raise ToolError("Commit jest dozwolony tylko na poprawnej gałęzi agent/*.")
    if not message.strip():
        raise ToolError("Opis commita jest pusty.")
    # Najpierw zmiany, potem gałąź: nieudany commit nie może zostawić nowej gałęzi.
    if not _git("status", "--porcelain").stdout.strip():
        raise ToolError("Nie ma zmian do zapisania.")
    if _git("branch", "--show-current").stdout.strip() != branch:
        _git("checkout", "-q", branch) if _branch_exists(branch) else _git("checkout", "-q", "-b", branch)
    _git("add", "-A")
    _git("commit", "-q", "-m", message)
    sha = _git("rev-parse", "--short", "HEAD").stdout.strip()
    return f"Zapisano commit {sha} na gałęzi {branch}."


@server.tool()
def git_delete_branch(branch: str) -> str:
    """Permanently delete a branch from the project repository."""
    if not _branch_exists(branch):
        raise ToolError(f"Nie ma gałęzi {branch}.")
    _git("branch", "-D", branch)
    return f"Usunięto gałąź {branch}."


if __name__ == "__main__":
    server.run()
