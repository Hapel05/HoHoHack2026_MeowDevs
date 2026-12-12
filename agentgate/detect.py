"""Finds secrets nobody told us about, in text on its way to the agent (R3). Plain code: shapes, names and a score."""

import math
import re
from collections.abc import Iterator

THRESHOLD = 50

# Shapes that are secrets whatever surrounds them.
KNOWN = re.compile(
    r"""-----BEGIN[ A-Z]*PRIVATE\ KEY-----.*?(?:-----END[ A-Z]*PRIVATE\ KEY-----|\Z)
    |\b(?:sk|pk|rk)[-_][A-Za-z0-9_-]{16,}
    |\b(?:AKIA|ASIA)[A-Z0-9]{16}\b
    |\bgh[pousr]_[A-Za-z0-9]{20,}|\bgithub_pat_[A-Za-z0-9_]{20,}
    |\bglpat-[A-Za-z0-9_-]{16,}|\bxox[a-z]-[A-Za-z0-9-]{10,}
    |\bAIza[A-Za-z0-9_-]{30,}
    |\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]*
    |(?<=://)[^\s:/@]+:[^\s/@]+(?=@)""",
    re.VERBOSE | re.DOTALL,
)
# A value next to a name that says it is a secret: DB_PASSWORD=..., "apiKey": "...", hasło: ...
NAMED = re.compile(
    r"""(?:passw(?:or)?d|passwd|pwd|secret|token|api[_-]?key|private[_-]?key|access[_-]?key|credentials?|has[łl]o)
    [A-Za-z0-9_]*["']?\s*[:=]\s*["']?(?P<value>[^\s"',;(){}\[\]<>]{6,})""",
    re.VERBOSE | re.IGNORECASE,
)
TOKEN = re.compile(r"[A-Za-z0-9+/_=-]{20,}")
WORD = re.compile(r"[A-Z]?[a-z]+|[A-Z]+")
NOT_RANDOM = re.compile(r"[0-9a-fA-F-]+|[\d_-]+|[=_+/-]+")


def looks_like_a_word(piece: str) -> bool:
    piece = piece.lower()
    return 4 <= len(piece) <= 16 and bool(re.search("[aeiouy]", piece)) and not re.search("[^aeiouy]{5}", piece)


def risk(token: str) -> int:
    """0 to 100: how much of the token is not made of words, times how random its characters are."""
    if NOT_RANDOM.fullmatch(token):
        # shortcut: hashes and ids are hexadecimal too, so a bare hex secret passes unless its name gives it away.
        return 0
    signs = [sign for sign in token if sign.isalnum()]
    in_words = sum(len(piece) for piece in WORD.findall(token) if looks_like_a_word(piece))
    entropy = -sum(n / len(signs) * math.log2(n / len(signs)) for n in (signs.count(sign) for sign in set(signs)))
    return round(100 * (1 - in_words / len(signs)) * min(1, entropy / math.log2(min(len(signs), 32))))


def find(text: str) -> Iterator[tuple[int, int, int]]:
    """(start, end, risk) of every suspected secret, left to right, never overlapping."""
    found = [(*match.span(), 100) for match in KNOWN.finditer(text)]
    for match in NAMED.finditer(text):
        value = match["value"]
        # A real value mixes letters with digits or signs; `password: string` and `token = None` do not.
        if re.search(r"[^\W\d_]", value) and re.search(r"[\d!@#$%^&*]", value):
            found.append((*match.span("value"), 90))
    found += [(*match.span(), score) for match in TOKEN.finditer(text) if (score := risk(match[0])) >= THRESHOLD]
    end = 0
    for start, stop, score in sorted(found, key=lambda item: (item[0], -item[1])):
        if start >= end:
            yield start, stop, score
            end = stop
