import sys
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError

from app.db import SessionLocal
from app.importer.parser import game_payload, loan_payload, read_records
from app.models import Game, Loan
from app.schemas import GameCreate, LoanImport
from app.services.members import get_or_create


def describe(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        parts = []
        for err in exc.errors():
            field = ".".join(str(p) for p in err["loc"])
            message = err["msg"].removeprefix("Value error, ")
            parts.append(f"{field}: {message}" if field else message)
        return "; ".join(parts)
    return str(exc)


def run(path: str) -> None:
    records = read_records(Path(path).read_text(encoding="utf-8"))
    counts = {"game": [0, 0], "loan": [0, 0]}
    rejected: list[tuple[int, str, str, str]] = []
    seen_skus: dict[str, int] = {}
    accepted_skus: set[str] = set()

    def reject(rec, kind, reason):
        counts.setdefault(kind, [0, 0])[1] += 1
        rejected.append((rec.line, kind, rec.fields.get("sku", "-").upper(), reason))

    def accept(kind):
        counts[kind][0] += 1

    with SessionLocal() as db:
        games = [r for r in records if r.fields.get("record", "").lower() == "game"]
        loans = [r for r in records if r.fields.get("record", "").lower() == "loan"]
        for rec in records:
            if rec not in games and rec not in loans:
                reject(rec, "other", f"unknown record type '{rec.fields.get('record', '')}'")

        # ---------- games ----------
        for rec in games:
            sku = rec.fields.get("sku", "").strip().upper()
            if rec.error:
                reject(rec, "game", rec.error)
                continue
            if sku and sku in seen_skus:
                reject(rec, "game", f"duplicate SKU, first seen at line {seen_skus[sku]}")
                continue
            if sku:
                seen_skus[sku] = rec.line
            try:
                game = GameCreate(**game_payload(rec.fields))
            except ValueError as exc:
                reject(rec, "game", describe(exc))
                continue
            values = game.model_dump()
            stmt = insert(Game).values(**values)
            stmt = stmt.on_conflict_do_update(
                index_elements=["sku"],
                set_={k: stmt.excluded[k] for k in values if k != "sku"},
            )
            try:
                with db.begin_nested():
                    db.execute(stmt)
            except IntegrityError as exc:
                reject(rec, "game", f"database refused it: {exc.orig}")
                continue
            accepted_skus.add(game.sku)
            accept("game")

        # ---------- loans ----------
        for rec in loans:
            if rec.error:
                reject(rec, "loan", rec.error)
                continue
            try:
                data = LoanImport(**loan_payload(rec.fields))
            except ValueError as exc:
                reject(rec, "loan", describe(exc))
                continue
            if data.sku not in accepted_skus:
                reason = "was rejected" if data.sku in seen_skus else "is unknown"
                reject(rec, "loan", f"game {data.sku} {reason}")
                continue
            game = db.scalar(select(Game).where(Game.sku == data.sku))
            already = db.scalar(
                select(Loan.id).where(
                    Loan.game_id == game.id,
                    func.lower(Loan.borrower_name) == data.borrower_name.lower(),
                    Loan.borrowed_at == data.borrowed_at,
                )
            )
            if already:
                accept("loan")
                continue
            if data.returned_at is None:
                active = db.scalar(
                    select(func.count()).select_from(Loan).where(
                        Loan.game_id == game.id, Loan.returned_at.is_(None)
                    )
                )
                if active >= game.copies_owned:
                    reject(rec, "loan", f"no copy available ({active} active of {game.copies_owned} owned)")
                    continue
            try:
                with db.begin_nested():
                    member = get_or_create(db, data.borrower_name)
                    db.add(Loan(
                        game_id=game.id,
                        member_id=member.id,
                        borrower_name=data.borrower_name,
                        borrowed_at=data.borrowed_at,
                        due_at=data.due_at,
                        returned_at=data.returned_at,
                    ))
                    db.flush()
            except IntegrityError as exc:
                reject(rec, "loan", f"database refused it: {exc.orig}")
                continue
            accept("loan")

        db.commit()

    print(f"Import of {path}")
    for kind in ("game", "loan"):
        ok, ko = counts[kind]
        print(f"  {kind}s: {ok} accepted, {ko} rejected")
    if rejected:
        print("\nRejected records:")
        for line, kind, sku, reason in rejected:
            print(f"  line {line:<4} {kind:<5} {sku:<9} {reason}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: python -m app.importer <file>")
        sys.exit(2)
    run(sys.argv[1])