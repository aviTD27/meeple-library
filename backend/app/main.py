from fastapi import FastAPI

from app.errors import register_error_handlers
from app.routers import games

app = FastAPI(title="Meeple Library")
register_error_handlers(app)
app.include_router(games.router)

@app.get("/api/health")
def health():
    return {"status": "ok"}