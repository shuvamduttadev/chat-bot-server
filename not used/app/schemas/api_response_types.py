from typing import Generic, List, Optional, TypeVar

from pydantic import BaseModel

# ==============================
# Error Models
# ==============================


class ErrorDetail(BaseModel):
    field: Optional[str] = None
    message: str


class ErrorResponse(BaseModel):
    code: str
    message: str
    details: Optional[List[ErrorDetail]] = None


# ==============================
# Generic API Response
# ==============================

T = TypeVar("T")


class APIResponse(BaseModel, Generic[T]):
    success: bool
    data: Optional[T] = None
    message: Optional[str] = None
    error: Optional[ErrorResponse] = None
