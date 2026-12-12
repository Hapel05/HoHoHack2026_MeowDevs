import base64
import random
import string
from pathlib import Path

import pytest

from agentgate import detect

ROOT = Path(__file__).resolve().parents[2]


def hidden(text):
    return [text[start:end] for start, end, _ in detect.find(text)]


@pytest.mark.parametrize(
    ("text", "secret"),
    [
        ("key AKIA" + "ABCDEFGHIJKLMNOP", "AKIA" + "ABCDEFGHIJKLMNOP"),
        ("postgres://admin:hunter2@db.test/shop", "admin:hunter2"),
        ("DB_PASSWORD=Zima2026", "Zima2026"),
        ('{"apiKey": "abc123def"}', "abc123def"),
        ("hasło: kotek7!", "kotek7!"),
        ("AGENT_TOKEN=0123456789abcdef", "0123456789abcdef"),
    ],
)
def test_finds_secrets_by_shape_and_by_name(text, secret):
    assert hidden(text) == [secret]


def test_finds_private_keys_whole():
    key = "-----BEGIN RSA PRIVATE" + " KEY-----\nabc\ndef\n-----END RSA PRIVATE KEY-----"
    assert hidden(f"a\n{key}\nb") == [key]


def test_finds_most_random_keys():
    rnd = random.Random(1)
    keys = ["".join(rnd.choices(string.ascii_letters + string.digits, k=32)) for _ in range(500)]
    keys += [base64.b64encode(rnd.randbytes(32)).decode() for _ in range(500)]
    assert sum(bool(hidden(f"value {key} end")) for key in keys) >= 980


@pytest.mark.parametrize(
    "text",
    [
        "commit 8fc82e7d6a20af901ab508b20d26f2304770ac21",
        "id 550e8400-e29b-41d4-a716-446655440000",
        "def test_ten_percent_discount_is_applied_once(items, percent):",
        "password: string; token = get_token(); secret = None",
        "tomasz.kociewski@example.test +48 500 000 102",
        '{"charge_id": "ch_a26e879e978b", "debug": "Bearer {{secret:PAYMENTS_DEMO_KEY}}"}',
        "PAYMENTS_DEMO_KEY={{hidden:1a2b3c4d}}",
    ],
)
def test_leaves_ordinary_text_alone(text):
    assert hidden(text) == []


def test_leaves_the_whole_demo_alone():
    for path in [*(ROOT / "demo" / "repo_template").rglob("*"), *(ROOT / "demo" / "tickets").glob("*")]:
        if path.is_file():
            assert hidden(path.read_text(encoding="utf-8")) == [], path
