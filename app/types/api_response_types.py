from typing import Optional, List, Generic, TypeVar
from pydantic import BaseModel
from pydantic.generics import GenericModel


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


class APIResponse(GenericModel, Generic[T]):
    success: bool
    data: Optional[T] = None
    message: Optional[str] = None
    error: Optional[ErrorResponse] = None