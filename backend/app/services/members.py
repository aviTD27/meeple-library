from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Member


def get_or_create(db: Session, raw_name: str) -> Member:
    name = raw_name.strip()
    db.execute(insert(Member).values(name=name).on_conflict_do_nothing())
    return db.scalar(select(Member).where(func.lower(Member.name) == name.lower()))