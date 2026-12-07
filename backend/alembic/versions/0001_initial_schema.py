"""initial schema

Revision ID: 0001
Revises:
"""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

CATEGORIES = "('strategy', 'family', 'party', 'cooperative', 'card')"


def upgrade() -> None:
    op.create_table(
        "game",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("sku", sa.String(8), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("category", sa.String(20), nullable=False),
        sa.Column("min_players", sa.SmallInteger, nullable=False),
        sa.Column("max_players", sa.SmallInteger, nullable=False),
        sa.Column("playtime_minutes", sa.SmallInteger, nullable=False),
        sa.Column("min_age", sa.SmallInteger, nullable=False),
        sa.Column("copies_owned", sa.Integer, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("sku", name="uq_game_sku"),
        sa.CheckConstraint("sku ~ '^ASM-[0-9]{4}$'", name="ck_game_sku_format"),
        sa.CheckConstraint("title = btrim(title) AND char_length(title) >= 1", name="ck_game_title_trimmed"),
        sa.CheckConstraint(f"category IN {CATEGORIES}", name="ck_game_category"),
        sa.CheckConstraint("min_players BETWEEN 1 AND 20", name="ck_game_min_players"),
        sa.CheckConstraint("max_players BETWEEN 1 AND 20 AND max_players >= min_players", name="ck_game_max_players"),
        sa.CheckConstraint("playtime_minutes BETWEEN 5 AND 600", name="ck_game_playtime"),
        sa.CheckConstraint("min_age BETWEEN 3 AND 18", name="ck_game_min_age"),
        sa.CheckConstraint("copies_owned >= 0", name="ck_game_copies_owned"),
    )
    op.create_table(
        "loan",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "game_id",
            sa.Integer,
            sa.ForeignKey("game.id", name="fk_loan_game", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("borrower_name", sa.String(80), nullable=False),
        sa.Column("borrowed_at", sa.Date, nullable=False),
        sa.Column("due_at", sa.Date, nullable=False),
        sa.Column("returned_at", sa.Date, nullable=True),
        sa.CheckConstraint(
            "borrower_name = btrim(borrower_name) AND char_length(borrower_name) >= 1",
            name="ck_loan_borrower_trimmed",
        ),
        sa.CheckConstraint("due_at > borrowed_at", name="ck_loan_due_after_borrowed"),
        sa.CheckConstraint(
            "returned_at IS NULL OR returned_at >= borrowed_at",
            name="ck_loan_returned_after_borrowed",
        ),
    )
    op.create_index(
        "ix_loan_active", "loan", ["game_id"], postgresql_where=sa.text("returned_at IS NULL")
    )


def downgrade() -> None:
    op.drop_index("ix_loan_active", table_name="loan")
    op.drop_table("loan")
    op.drop_table("game")