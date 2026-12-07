from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import Category, GameDetail, GamePage, GameUpdate, LoanCreate, LoanOut
from app.services import games as game_service
from app.services import loans as loan_service

router = APIRouter(prefix="/api/games", tags=["games"])


@router.get("", response_model=GamePage)
def list_games(
    q: str | None = None,
    category: Category | None = None,
    players: int | None = Query(default=None, ge=1, le=20),
    available: bool | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return game_service.list_games(db, q, category, players, available, page, page_size)


@router.get("/{game_id}", response_model=GameDetail)
def get_game(game_id: int, db: Session = Depends(get_db)):
    return game_service.get_detail(db, game_id)


@router.patch("/{game_id}", response_model=GameDetail)
def update_game(game_id: int, body: GameUpdate, db: Session = Depends(get_db)):
    return game_service.update_game(db, game_id, body)


@router.post("/{game_id}/loans", response_model=LoanOut, status_code=201)
def lend_game(game_id: int, body: LoanCreate, db: Session = Depends(get_db)):
    return loan_service.lend(db, game_id, body)