from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Enum, ForeignKey, Table
from sqlalchemy.orm import relationship
from app.database import Base
import enum
from datetime import datetime

# Перечисления
class ProductCategory(str, enum.Enum):
    frozen = "Замороженный"
    meat = "Мясной"
    vegetables = "Овощи"
    greens = "Зелень"
    spices = "Специи"
    cereals = "Крупы"
    canned = "Консервы"
    liquid = "Жидкость"
    sweets = "Сладости"

class DishCategory(str, enum.Enum):
    dessert = "Десерт"
    first = "Первое"
    second = "Второе"
    drink = "Напиток"
    salad = "Салат"
    soup = "Суп"
    snack = "Перекус"

class CookingRequirement(str, enum.Enum):
    requires_cooking = "Требует приготовления"
    ready_to_eat = "Готовый к употреблению"

# Модель продукта
class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    photos = Column(String, nullable=True)  # JSON-строка со списком URL
    calories = Column(Float, nullable=False)
    proteins = Column(Float, nullable=False)
    fats = Column(Float, nullable=False)
    carbohydrates = Column(Float, nullable=False)
    composition = Column(String, nullable=True)  # текстовое описание
    category = Column(Enum(ProductCategory), nullable=False)
    cooking_required = Column(Enum(CookingRequirement), nullable=False)
    vegan = Column(Boolean, default=False)
    gluten_free = Column(Boolean, default=False)
    sugar_free = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, nullable=True, onupdate=datetime.utcnow)

    # Использование продукта в блюдах
    dish_associations = relationship("DishProduct", back_populates="product")

# Ассоциативная таблица для состава блюда
class DishProduct(Base):
    __tablename__ = "dish_products"

    id = Column(Integer, primary_key=True, index=True)
    dish_id = Column(Integer, ForeignKey("dishes.id", ondelete="CASCADE"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="RESTRICT"), nullable=False)
    quantity = Column(Float, nullable=False)  # граммы на порцию

    dish = relationship("Dish", back_populates="product_associations")
    product = relationship("Product", back_populates="dish_associations")

# Модель блюда
class Dish(Base):
    __tablename__ = "dishes"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    photos = Column(String, nullable=True)
    calories = Column(Float, nullable=False)
    proteins = Column(Float, nullable=False)
    fats = Column(Float, nullable=False)
    carbohydrates = Column(Float, nullable=False)
    serving_size = Column(Float, nullable=False)  # граммы
    category = Column(Enum(DishCategory), nullable=False)
    vegan = Column(Boolean, default=False)
    gluten_free = Column(Boolean, default=False)
    sugar_free = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, nullable=True, onupdate=datetime.utcnow)

    product_associations = relationship("DishProduct", back_populates="dish", cascade="all, delete-orphan")