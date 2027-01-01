from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        locations = {
            str(part)
            for error in exc.errors()
            for part in (error.get("loc") or ())
        }
        if "rating" in locations:
            code = "INVALID_RATING"
            message = "评分必须是 1–5 的整数"
        else:
            code = "INVALID_ARGUMENT"
            message = "请求参数不合法"
        return JSONResponse(
            status_code=400,
            content={"code": code, "message": message},
        )
