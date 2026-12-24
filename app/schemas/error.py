from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    field: str
    message: str
    type: str


class ErrorContent(BaseModel):
    code: str
    message: str
    details: list[ErrorDetail] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    error: ErrorContent
