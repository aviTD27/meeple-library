from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.db import engine


def test_cr1_upgrade_links_loans_and_rollback_keeps_names():
    cfg = Config("alembic.ini")

    # 1. Go back to the v1 schema and insert v1-style data (no members)
    command.downgrade(cfg, "0001")
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE loan, game RESTART IDENTITY CASCADE"))
        conn.execute(text(
            "INSERT INTO game (sku, title, category, min_players, max_players, playtime_minutes, min_age, copies_owned) "
            "VALUES ('ASM-0001', 'Catan', 'strategy', 3, 4, 90, 10, 5)"
        ))
        conn.execute(text(
            "INSERT INTO loan (game_id, borrower_name, borrowed_at, due_at, returned_at) VALUES "
            "(1, 'alex',    '2026-11-02', '2026-11-16', '2026-11-14'), "
            "(1, 'Alex',    '2026-11-20', '2026-12-04', NULL), "
            "(1, 'CAMILLE', '2026-11-27', '2026-12-11', NULL), "
            "(1, 'camille', '2026-11-25', '2026-12-09', NULL)"
        ))

    # 2. Upgrade: one member per person, EARLIEST spelling, every loan linked
    command.upgrade(cfg, "head")
    with engine.connect() as conn:
        names = conn.scalars(text("SELECT name FROM member ORDER BY name")).all()
        unlinked = conn.scalar(text("SELECT count(*) FROM loan WHERE member_id IS NULL"))
    assert names == ["alex", "camille"]
    assert unlinked == 0

    # 3. Rollback: member table gone, every original borrower name intact
    command.downgrade(cfg, "0001")
    with engine.connect() as conn:
        borrowers = conn.scalars(text("SELECT borrower_name FROM loan ORDER BY id")).all()
        member_table = conn.scalar(text("SELECT to_regclass('member')"))
    assert borrowers == ["alex", "Alex", "CAMILLE", "camille"]
    assert member_table is None

    # 4. Leave the test database at the latest version for the next tests
    command.upgrade(cfg, "head")