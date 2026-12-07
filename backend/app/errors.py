from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, field: str | None = None, errors=None):
        self.status = status
        self.code = code
        self.message = message
        if errors is not None:
            self.errors = errors
        else:
            self.errors = [{"field": field, "message": message}] if field else []


def _clean(msg: str) -> str:
    return msg.removeprefix("Value error, ")


def from_validation(exc: ValidationError) -> ApiError:
    errors = [
        {"field": str(e["loc"][-1]) if e["loc"] else None, "message": _clean(e["msg"])}
        for e in exc.errors()
    ]
    return ApiError(422, "validation_error", "Some fields are invalid.", errors=errors)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def handle_api_error(_: Request, exc: ApiError):
        return JSONResponse(
            status_code=exc.status,
            content={"code": exc.code, "message": exc.message, "errors": exc.errors},
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation(_: Request, exc: RequestValidationError):
        errors = []
        for e in exc.errors():
            loc = [str(p) for p in e["loc"] if p not in ("body", "query", "path")]
            errors.append({"field": loc[-1] if loc else None, "message": _clean(e["msg"])})
        return JSONResponse(
            status_code=422,
            content={"code": "validation_error", "message": "Some fields are invalid.", "errors": errors},
        )