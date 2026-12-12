import sqlite3

import pytest

from agentgate.preview import effect


@pytest.fixture
def database(tmp_path):
    path = tmp_path / "shop.sqlite"
    with sqlite3.connect(path) as db:
        db.executescript("""
            CREATE TABLE customers (id INTEGER PRIMARY KEY, plan TEXT);
            INSERT INTO customers VALUES (1, 'pro'), (2, 'basic'), (3, 'basic');
            CREATE TABLE "odd ""name" (x); INSERT INTO "odd ""name" VALUES (1);
        """)
    db.close()
    return path


@pytest.mark.parametrize(
    ("sql", "expected"),
    [
        ("DELETE FROM customers WHERE id = 2", "usunie 1 z 3 wierszy w tabeli customers"),
        ("DELETE FROM customers WHERE plan = 'basic' OR id > 0", "usunie 3 z 3 wierszy w tabeli customers"),
        ("UPDATE customers SET plan = 'pro'", "zmieni 2 z 3 wierszy w tabeli customers"),
        ("INSERT INTO customers VALUES (9, 'pro')", "doda 1 wierszy w tabeli customers"),
        ("DROP TABLE customers", "usunie całą tabelę customers (3 wierszy)"),
        ("DELETE FROM customers WHERE id = 99", "nie zmieni żadnego wiersza"),
        ("DELETE FROM nothing", "polecenie się nie powiedzie"),
        ("ATTACH 'stolen.sqlite' AS x", "polecenie się nie powiedzie"),
        ("VACUUM INTO 'stolen.sqlite'", "polecenie się nie powiedzie"),
        ("SELECT randomblob(900000000)", "polecenie się nie powiedzie"),
        ("WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) SELECT count(*) FROM c", "interrupted"),
    ],
)
def test_counts_the_effect_and_leaves_the_real_database_alone(database, monkeypatch, sql, expected):
    monkeypatch.chdir(database.parent)
    monkeypatch.setattr("agentgate.preview.MAX_SECONDS", 0.3)
    original = database.read_bytes()
    assert expected in effect(database, sql)
    assert database.read_bytes() == original and [path.name for path in database.parent.iterdir()] == ["shop.sqlite"]


def test_says_so_when_there_is_no_database(tmp_path):
    assert effect(tmp_path / "missing.sqlite", "DELETE FROM customers") == "Skutek: nie udało się go policzyć."
