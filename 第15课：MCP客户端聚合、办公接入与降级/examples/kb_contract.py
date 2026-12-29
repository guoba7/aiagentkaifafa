"""第43页练习：第三个服务的严格只读输入合同；在既有 Contract 上扩展。"""
from pydantic import Field, field_validator
from contracts15 import Contract


class KBInput(Contract):
    # 继承 extra='forbid', strict=True：path、file_path、uri、sql 等任意路径字段一律拒绝。
    query: str = Field(min_length=1, max_length=40)
    top_k: int = Field(default=5, ge=1, le=10)
    doc_id: str | None = Field(default=None, pattern=r'^KB-[0-9]{3}$')

    @field_validator('query')
    @classmethod
    def not_blank(cls, v):
        if not v.strip():
            raise ValueError('query不能全空白')
        return v.strip()
