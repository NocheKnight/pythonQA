from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from app.database import async_session
from app import crud, schemas
from app.models import ProductCategory
import json

router = APIRouter(prefix="/products", tags=["products"])

async def get_db():
    async with async_session() as session:
        yield session

@router.post("/", response_model=schemas.ProductOut)
async def create_product(
    name: str = Form(...),
    calories: float = Form(...),
    proteins: float = Form(...),
    fats: float = Form(...),
    carbohydrates: float = Form(...),
    category: ProductCategory = Form(...),
    cooking_required: str = Form(...),
    composition: Optional[str] = Form(None),
    vegan: bool = Form(False),
    gluten_free: bool = Form(False),
    sugar_free: bool = Form(False),
    photos: List[UploadFile] = File(default=[]),
    db: AsyncSession = Depends(get_db),
):
    # Тут можно было бы принимать JSON, но из-за загрузки файлов используем Form.
    # Создаём объект ProductCreate для валидации
    try:
        product_data = schemas.ProductCreate(
            name=name,
            calories=calories,
            proteins=proteins,
            fats=fats,
            carbohydrates=carbohydrates,
            category=category,
            cooking_required=cooking_required,
            composition=composition,
            vegan=vegan,
            gluten_free=gluten_free,
            sugar_free=sugar_free,
        )
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))
    product = await crud.create_product(db, product_data, photos)
    return product

@router.get("/{product_id}", response_model=schemas.ProductOut)
async def get_product(product_id: int, db: AsyncSession = Depends(get_db)):
    product = await crud.get_product(db, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Продукт не найден")
    return product

@router.put("/{product_id}", response_model=schemas.ProductOut)
async def update_product(
    product_id: int,
    name: Optional[str] = Form(None),
    calories: Optional[float] = Form(None),
    proteins: Optional[float] = Form(None),
    fats: Optional[float] = Form(None),
    carbohydrates: Optional[float] = Form(None),
    category: Optional[ProductCategory] = Form(None),
    cooking_required: Optional[str] = Form(None),
    composition: Optional[str] = Form(None),
    vegan: Optional[bool] = Form(None),
    gluten_free: Optional[bool] = Form(None),
    sugar_free: Optional[bool] = Form(None),
    photos: List[UploadFile] = File(default=[]),
    db: AsyncSession = Depends(get_db),
):
    update_data_dict = {k: v for k, v in {
        "name": name, "calories": calories, "proteins": proteins,
        "fats": fats, "carbohydrates": carbohydrates, "category": category,
        "cooking_required": cooking_required, "composition": composition,
        "vegan": vegan, "gluten_free": gluten_free, "sugar_free": sugar_free
    }.items() if v is not None}
    try:
        update_data = schemas.ProductUpdate(**update_data_dict)
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))
    product = await crud.update_product(db, product_id, update_data, photos if photos else None)
    if not product:
        raise HTTPException(status_code=404, detail="Продукт не найден")
    return product

@router.delete("/{product_id}")
async def delete_product(product_id: int, db: AsyncSession = Depends(get_db)):
    success, blocking_dishes = await crud.delete_product(db, product_id)
    if success:
        return {"detail": "Продукт удалён"}
    if blocking_dishes is not None:
        raise HTTPException(
            status_code=400,
            detail=f"Невозможно удалить продукт, он используется в блюдах: {', '.join(blocking_dishes)}"
        )
    raise HTTPException(status_code=404, detail="Продукт не найден")

@router.get("/", response_model=List[schemas.ProductOut])
async def list_products(
    category: Optional[ProductCategory] = None,
    cooking_required: Optional[str] = None,
    vegan: Optional[bool] = None,
    gluten_free: Optional[bool] = None,
    sugar_free: Optional[bool] = None,
    search: Optional[str] = None,
    sort_by: Optional[str] = Query(None, pattern="^(name|calories|proteins|fats|carbohydrates)$"),
    db: AsyncSession = Depends(get_db),
):
    products = await crud.get_products(db, category=category, cooking_required=cooking_required,
                                       vegan=vegan, gluten_free=gluten_free, sugar_free=sugar_free,
                                       search=search, sort_by=sort_by)
    return products

@router.delete("/{product_id}/photos/{photo_index}")
async def delete_product_photo_endpoint(product_id: int, photo_index: int, db: AsyncSession = Depends(get_db)):
    success = await crud.remove_product_photo(db, product_id, photo_index)
    if not success:
        raise HTTPException(status_code=404, detail="Фото не найдено")
    return {"status": "ok"}