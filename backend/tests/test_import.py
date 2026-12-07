from sqlalchemy import func, select

from app.db import SessionLocal
from app.importer.__main__ import run
from app.models import Game, Loan


def row_counts():
    with SessionLocal() as db:
        return (
            db.scalar(select(func.count()).select_from(Game)),
            db.scalar(select(func.count()).select_from(Loan)),
        )


def test_seed_import_report(capsys):
    run("seed/library.txt")
    out = capsys.readouterr().out
    assert "games: 9 accepted, 5 rejected" in out
    assert "loans: 5 accepted, 4 rejected" in out
    assert "missing required field: title" in out
    assert "duplicate SKU, first seen at line 13" in out
    assert row_counts() == (9, 5)


def test_import_twice_creates_no_duplicates(capsys):
    run("seed/library.txt")
    run("seed/library.txt")
    out = capsys.readouterr().out
    assert out.count("games: 9 accepted, 5 rejected") == 2
    assert row_counts() == (9, 5)