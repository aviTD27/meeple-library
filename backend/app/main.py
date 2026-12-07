from fastapi import FastAPI

app = FastAPI(title="Meeple Library")

@app.get("/api/health")
def health():
    return {"status": "ok"}