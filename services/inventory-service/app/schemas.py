from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ItemBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    category: str = Field(default="other", min_length=1, max_length=60)
    volume_ml: float = Field(gt=0)
    full_weight_g: float = Field(gt=0)
    empty_weight_g: float = Field(gt=0)
    min_stock_ml: float = Field(default=0, ge=0)

    @model_validator(mode="after")
    def check_weights(self):
        if self.full_weight_g <= self.empty_weight_g:
            raise ValueError("full_weight_g must be greater than empty_weight_g")
        return self


class ItemCreate(ItemBase):
    pass


class ItemUpdate(ItemBase):
    pass


class ItemRead(ItemBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    remaining_ml: float | None = None
    fill_percent: float | None = None
    last_counted_at: datetime | None = None


class WeighingCreate(BaseModel):
    weight_g: float = Field(gt=0)


class WeighingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_id: int
    weight_g: float
    remaining_ml: float
    counted_at: datetime


class HealthRead(BaseModel):
    status: str
    service: str
    database: str
