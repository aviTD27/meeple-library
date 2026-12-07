from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError, from_validation
from app.models import Game, Loan
from app.schemas import GameCreate, GameDetail, GameFields, GameOut, GamePage, GameUpdate, LoanOut

ACTIVE = Loan.returned_at.is_(None)
EDITABLE = ["title", "category", "min_players", "max_players", "playtime_minutes", "min_age", "copies_owned"]


def to_out(game: Game, active: int) -> GameOut:
    return GameOut(**GameFields.model_validate(game).model_dump(), copies_available=game.copies_owned - active)


def count_active(db: Session, game_id: int) -> int:
    return db.scalar(select(func.count()).select_from(Loan).where(Loan.game_id == game_id, ACTIVE))


def get_game_or_404(db: Session, game_id: int, lock: bool = False) -> Game:
    stmt = select(Game).where(Game.id == game_id)
    if lock:
        stmt = stmt.with_for_update()
    game = db.scalar(stmt)
    if game is None:
        raise ApiError(404, "not_found", f"Game {game_id} not found.")
    return game


def list_games(db, q, category, players, available, page, page_size) -> GamePage:
    active = (
        select(Loan.game_id, func.count().label("n")).where(ACTIVE).group_by(Loan.game_id).subquery()
    )
    active_n = func.coalesce(active.c.n, 0)
    stmt = select(Game, active_n.label("active")).outerjoin(active, active.c.game_id == Game.id)
    if q:
        stmt = stmt.where(Game.title.ilike(f"%{q}%"))
    if category:
        stmt = stmt.where(Game.category == category)
    if players:
        stmt = stmt.where(Game.min_players <= players, Game.max_players >= players)
    if available is True:
        stmt = stmt.where(Game.copies_owned - active_n > 0)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.execute(
        stmt.order_by(Game.title, Game.id).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return GamePage(items=[to_out(g, n) for g, n in rows], total=total, page=page, page_size=page_size)


def get_detail(db: Session, game_id: int) -> GameDetail:
    game = get_game_or_404(db, game_id)
    loans = db.scalars(select(Loan).where(Loan.game_id == game_id, ACTIVE).order_by(Loan.due_at)).all()
    return GameDetail(
        **to_out(game, len(loans)).model_dump(),
        active_loans=[LoanOut.model_validate(loan) for loan in loans],
    )


def update_game(db: Session, game_id: int, patch: GameUpdate) -> GameDetail:
    changes = patch.model_dump(exclude_unset=True)
    if "sku" in changes:
        raise ApiError(422, "validation_error", "SKU cannot be changed.", field="sku")

    game = get_game_or_404(db, game_id, lock=True)
    current = {name: getattr(game, name) for name in ["sku", *EDITABLE]}
    merged = {**current, **changes}

    mn, mx = merged.get("min_players"), merged.get("max_players")
    if isinstance(mn, int) and isinstance(mx, int) and mx < mn:
        raise ApiError(
            422, "validation_error",
            f"Must be greater than or equal to min players ({mn}).", field="max_players",
        )
    try:
        valid = GameCreate.model_validate(merged)
    except ValidationError as exc:
        raise from_validation(exc)

    active = count_active(db, game_id)
    if valid.copies_owned < active:
        raise ApiError(
            409, "copies_below_active_loans",
            f"{active} copies are on loan, so copies owned cannot go below {active}.",
            field="copies_owned",
        )

    for name in changes:
        setattr(game, name, getattr(valid, name))
    db.commit()
    return get_detail(db, game_id)