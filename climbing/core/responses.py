from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel
from sqlmodel import Field


class ErrorModel(BaseModel):
    """Standard error model"""

    detail: str = Field(title="Описание ошибки")


class ResponseModel:
    """OpenAPI respoonse model"""

    code: int
    description: str = Field(title="Описание ошибки")
    example: ErrorModel = ErrorModel(detail="Пример")

    def __init__(
        self, code: int, description: str, model: ErrorModel | None = None
    ) -> None:
        self.code = code
        self.description = description
        if model is None:
            model = ErrorModel(detail=description)
        self.example = model

    def docs(self) -> dict[int | str, dict[str, Any]]:
        """Returns OpenAPI response scheme"""
        return {
            self.code: {
                "description": self.description,
                "model": ErrorModel,
                "content": {"application/json": {"example": self.example.model_dump()}},
            }
        }

    def exception(self) -> HTTPException:
        """Returns FastAPI's HTTPException"""
        return HTTPException(self.code, self.example.detail)


ACCESS_DENIED = ResponseModel(
    403,
    "You are not owner of this object",
    ErrorModel(detail="You are not owner of this object"),
)
TOURIST_ROUTE_CREATION_DENIED = ResponseModel(403, "Tourists cannot create routes")
SUPERUSER_REQUIRED = ResponseModel(
    403, "Not a superuser", ErrorModel(detail="You are not a superuser")
)
UNAUTHORIZED = ResponseModel(
    401,
    "Unauthorized",
    ErrorModel(detail="Unauthorized"),
)

ID_NOT_FOUND = ResponseModel(
    404,
    "Item with ID not found",
    ErrorModel(detail="Item with ID not found"),
)
INTEGRITY_ERROR = ResponseModel(
    400,
    "Integrity error occured",
    ErrorModel(detail="Integrity error occured"),
)
INCOMPLETE_FILE_SENT = ResponseModel(
    400, "Either Content-Type or Content-Length headers not set"
)
