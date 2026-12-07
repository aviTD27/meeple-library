from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import today
from app.errors import ApiError
from app.models import Loan, Member
from app.schemas import LoanCreate, LoanOut
from app.services.games import count_active, get_game_or_404
from app.services.members import get_or_create

DEFAULT_DAYS = 14
MAX_DAYS = 60


def lend(db: Session, game_id: int, body: LoanCreate) -> LoanOut:
    now = today()
    due = body.due_at or now + timedelta(days=DEFAULT_DAYS)
    if due <= now:
        raise ApiError(422, "validation_error", "Due date must be in the future.", field="due_at")
    if due > now + timedelta(days=MAX_DAYS):
        raise ApiError(
            422, "validation_error",
            f"Due date must be at most {MAX_DAYS} days ahead ({now + timedelta(days=MAX_DAYS)}).",
            field="due_at",
        )
    if body.member_id is None and not body.borrower_name:
        raise ApiError(422, "validation_error", "Borrower name is required.", field="borrower_name")

    game = get_game_or_404(db, game_id, lock=True)
    active = count_active(db, game.id)
    if active >= game.copies_owned:
        raise ApiError(
            409, "no_copy_available",
            f"No copy of {game.title} is available ({active} of {game.copies_owned} on loan).",
        )

    if body.member_id is not None:
        member = db.get(Member, body.member_id)
        if member is None:
            raise ApiError(422, "validation_error", f"Member {body.member_id} not found.", field="member_id")
        typed_name = body.borrower_name or member.name
    else:
        member = get_or_create(db, body.borrower_name)
        typed_name = body.borrower_name

    loan = Loan(game_id=game.id, member_id=member.id, borrower_name=typed_name, borrowed_at=now, due_at=due)
    db.add(loan)
    db.commit()
    db.refresh(loan)
    return LoanOut.model_validate(loan)


def return_loan(db: Session, loan_id: int) -> LoanOut:
    loan = db.scalar(select(Loan).where(Loan.id == loan_id).with_for_update())
    if loan is None:
        raise ApiError(404, "not_found", f"Loan {loan_id} not found.")
    if loan.returned_at is not None:
        raise ApiError(409, "loan_already_returned", f"This loan was already returned on {loan.returned_at}.")
    loan.returned_at = today()
    db.commit()
    db.refresh(loan)
    return LoanOut.model_validate(loan)