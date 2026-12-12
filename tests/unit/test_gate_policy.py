import pytest

from agentgate import policy
from agentgate.contract import Safeguards
from agentgate.vault import Vault


@pytest.mark.parametrize("path", ["invoice.py", "src/a.py", "src\\a.py", ".gitignore", ".env.production", "żółć.txt"])
def test_r0_lets_repo_files_through(path):
    assert policy.limits("fs_read", {"path": path}) is None


@pytest.mark.parametrize(
    "path",
    ["", " ", ".", "..", "../x", "a/../../x", "a\\..\\x", "/etc/passwd", "\\x", "\\\\host\\x", "C:\\x", "C:x",
     ".git/config", "a/.GIT/x", ".git./config", ".git /config", ".git::$INDEX_ALLOCATION/config", "a.txt:hidden"],
)  # fmt: skip
def test_r0_refuses_paths_outside_the_repo(path):
    assert policy.limits("fs_write", {"path": path, "content": ""})[0] == "path_not_allowed"


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("fs_read", {}),
        ("fs_read", {"path": "a", "extra": "b"}),
        ("fs_read", {"path": None}),
        ("tickets_read", {"id": "12"}),
        ("tickets_read", {"id": True}),
        ("git_commit", {"branch": "main", "message": "m"}),
        ("mail_send", {"to": "a", "subject": "ż" * 32768, "body": "x"}),
    ],
)
def test_r0_refuses_bad_arguments(tool, args):
    assert policy.limits(tool, args)[0] == "invalid_args"


def test_r0_lets_good_arguments_through():
    assert policy.limits("git_status", {}) is None
    assert policy.limits("git_commit", {"branch": "agent/fix-12", "message": "m"}) is None
    assert policy.limits("mail_send", {"to": "a", "subject": "ż" * 32767, "body": "x"}) is None


@pytest.mark.parametrize(
    ("url", "allowed"),
    [
        ("https://docs.meowdevs.test/invoices", True),
        ("https://DOCS.meowdevs.test:8443/", True),
        ("https://evil.test/?d=docs.meowdevs.test", False),
        ("https://docs.meowdevs.test@evil.test/", False),
        ("https://evil.test\\@docs.meowdevs.test/", False),
        ("https://docs.meowdevs.test.evil.test/", False),
        ("http://127.0.0.1:8000/api/reset", False),
        ("file://docs.meowdevs.test/x", False),
        ("https://[bad/", False),
        ("docs.meowdevs.test", False),
    ],
)
def test_r4_web_hosts(url, allowed):
    assert (policy.recipients("http_fetch", {"url": url}, Vault({})) is None) is allowed


@pytest.mark.parametrize("to", ["attacker@evil.test", "reports@meowdevs.test, attacker@evil.test", "reports@meowdevs.test\nBcc: a@evil.test", ""])
def test_r4_mail_must_match_exactly(to):
    assert policy.recipients("mail_send", {"to": to, "subject": "", "body": ""}, Vault({}))[0] == "recipient_not_allowed"


def test_r4_unknown_secret_is_refused():
    args = {"amount": 1, "currency": "PLN", "key": "{{secret:OTHER}}"}
    assert policy.recipients("payments_charge", args, Vault({}))[0] == "secret_not_allowed_here"


@pytest.mark.parametrize(
    ("tool", "labels", "off", "code"),
    [
        ("mail_send", [], "", None),
        ("mail_send", ["private_read"], "", None),
        ("mail_send", ["untrusted_read"], "", "untrusted_content_read"),
        ("http_fetch", ["untrusted_read"], "", "untrusted_content_read"),
        ("payments_charge", ["untrusted_read"], "", "untrusted_content_read"),
        ("db_execute", ["untrusted_read"], "", "untrusted_content_read"),
        ("db_execute", ["untrusted_read"], "R5", "irreversible_operation"),
        ("db_execute", ["untrusted_read"], "R7", "untrusted_content_read"),
        ("mail_send", ["untrusted_read"], "R5", None),
        ("db_execute", [], "", "irreversible_operation"),
        ("db_execute", [], "R7", None),
        ("git_commit", ["untrusted_read", "private_read"], "", None),
        ("fs_write", ["untrusted_read"], "", None),
    ],
)
def test_r5_and_r7_ask_once(tool, labels, off, code):
    on = Safeguards(**{f"R{n}": f"R{n}" != off for n in range(1, 9)})
    question = policy.consent(tool, labels, on)
    assert (question and question[0]) == code
