"""members (CR-1)

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. New table: one row per person
    op.create_table(
        "member",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("name = btrim(name) AND char_length(name) >= 1", name="ck_member_name_trimmed"),
    )
    # "alex", "Alex" and "ALEX" can't be three members
    op.execute("CREATE UNIQUE INDEX uq_member_name_key ON member (lower(name))")

    # 2. Link column, nullable for now (existing loans have no member yet)
    op.add_column("loan", sa.Column("member_id", sa.Integer, nullable=True))
    op.create_foreign_key("fk_loan_member", "loan", "member", ["member_id"], ["id"], ondelete="RESTRICT")

    # 3. One member per person, spelled like that person's EARLIEST loan
    op.execute(
        """
        INSERT INTO member (name)
        SELECT DISTINCT ON (lower(btrim(borrower_name))) btrim(borrower_name)
        FROM loan
        ORDER BY lower(btrim(borrower_name)), borrowed_at, id
        """
    )

    # 4. Link every existing loan to its member
    op.execute(
        """
        UPDATE loan l
        SET member_id = m.id
        FROM member m
        WHERE lower(btrim(l.borrower_name)) = lower(m.name)
        """
    )

    # 5. Now every loan has a member: make it mandatory.
    #    If one were missing, this line fails and Postgres rolls back the WHOLE migration.
    op.alter_column("loan", "member_id", nullable=False)
    op.create_index("ix_loan_member_id", "loan", ["member_id"])


def downgrade() -> None:
    # borrower_name was never removed, so no name is lost
    op.drop_index("ix_loan_member_id", table_name="loan")
    op.drop_constraint("fk_loan_member", "loan", type_="foreignkey")
    op.drop_column("loan", "member_id")
    op.drop_table("member")