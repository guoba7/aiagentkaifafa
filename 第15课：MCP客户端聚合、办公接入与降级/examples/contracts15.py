from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

class Contract(BaseModel):
    model_config=ConfigDict(extra='forbid', strict=True)

class OrderInput(Contract):
    keyword: str=Field(min_length=1,max_length=40)
    status: Literal['paid','pending','cancelled']
    limit: int=Field(default=5,ge=1,le=10)

    @field_validator('keyword')
    @classmethod
    def not_blank(cls,v):
        if not v.strip(): raise ValueError('keyword不能全空白')
        return v.strip()

class OfficeInput(Contract):
    query: str=Field(min_length=1,max_length=40)
    top_k: int=Field(default=5,ge=1,le=10)

    @field_validator('query')
    @classmethod
    def not_blank(cls,v):
        if not v.strip(): raise ValueError('query不能全空白')
        return v.strip()

class UnifiedInput(OfficeInput):
    pass
