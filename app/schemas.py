from pydantic import BaseModel, Field, field_validator, model_validator
from typing import List, Optional
from datetime import datetime
from app.models import ProductCategory, DishCategory, CookingRequirement

# ... (все enum-ы остаются без изменений)

class ProductBase(BaseModel):
    name: str = Field(..., min_length=2)
    calories: float = Field(..., ge=0)
    proteins: float = Field(..., ge=0, le=100)
    fats: float = Field(..., ge=0, le=100)
    carbohydrates: float = Field(..., ge=0, le=100)
    composition: Optional[str] = None
    category: ProductCategory
    cooking_required: CookingRequirement
    vegan: bool = False
    gluten_free: bool = False
    sugar_free: bool = False

    @model_validator(mode='after')
    def check_sum_bju(self):
        if self.proteins + self.fats + self.carbohydrates > 100:
            raise ValueError("Сумма белков, жиров и углеводов на 100 г не может превышать 100")
        return self

class ProductCreate(ProductBase):
    pass

class ProductUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2)
    calories: Optional[float] = Field(None, ge=0)
    proteins: Optional[float] = Field(None, ge=0, le=100)
    fats: Optional[float] = Field(None, ge=0, le=100)
    carbohydrates: Optional[float] = Field(None, ge=0, le=100)
    composition: Optional[str] = None
    category: Optional[ProductCategory] = None
    cooking_required: Optional[CookingRequirement] = None
    vegan: Optional[bool] = None
    gluten_free: Optional[bool] = None
    sugar_free: Optional[bool] = None

    @model_validator(mode='after')
    def check_sum_bju_update(self):
        p = self.proteins
        f = self.fats
        c = self.carbohydrates
        if p is not None and f is not None and c is not None and (p + f + c) > 100:
            raise ValueError("Сумма белков, жиров и углеводов на 100 г не может превышать 100")
        return self

class ProductOut(ProductBase):
    id: int
    photos: Optional[List[str]] = []
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}  # вместо старого orm_mode

# ----- Блюдо -----
class DishProductIn(BaseModel):
    product_id: int
    quantity: float = Field(..., gt=0)

class DishBase(BaseModel):
    name: str = Field(..., min_length=2)
    serving_size: float = Field(..., gt=0)
    category: Optional[DishCategory] = None
    composition: List[DishProductIn] = Field(..., min_length=1)
    vegan: bool = False
    gluten_free: bool = False
    sugar_free: bool = False

class DishCreate(DishBase):
    pass

class DishUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2)
    serving_size: Optional[float] = Field(None, gt=0)
    category: Optional[DishCategory] = None
    composition: Optional[List[DishProductIn]] = None
    calories: Optional[float] = Field(None, ge=0)
    proteins: Optional[float] = Field(None, ge=0)
    fats: Optional[float] = Field(None, ge=0)
    carbohydrates: Optional[float] = Field(None, ge=0)
    vegan: Optional[bool] = None
    gluten_free: Optional[bool] = None
    sugar_free: Optional[bool] = None

class DishOut(BaseModel):
    id: int
    name: str
    photos: Optional[List[str]] = []
    calories: float
    proteins: float
    fats: float
    carbohydrates: float
    serving_size: float
    category: DishCategory
    vegan: bool
    gluten_free: bool
    sugar_free: bool
    composition: List[dict]
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}