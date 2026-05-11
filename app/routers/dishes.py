from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from app.database import async_session
from app import crud, schemas
from app.models import DishCategory
import json

router = APIRouter(prefix="/dishes", tags=["dishes"])

async def get_db():
    async with async_session() as session:
        yield session

@router.post("/", response_model=schemas.DishOut)
async def create_dish(
    name: str = Form(...),
    serving_size: float = Form(...),
    category: Optional[DishCategory] = Form(None),
    composition: str = Form(..., description="JSON-строка вида [{\"product_id\":1,\"quantity\":100}, ...]"),
    vegan: bool = Form(False),
    gluten_free: bool = Form(False),
    sugar_free: bool = Form(False),
    photos: List[UploadFile] = File(default=[]),
    db: AsyncSession = Depends(get_db),
):
    try:
        comp_list = json.loads(composition)
        comp_schema = [schemas.DishProductIn(**item) for item in comp_list]
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Некорректный состав: {e}")

    dish_data = schemas.DishCreate(
        name=name,
        serving_size=serving_size,
        category=category,
        composition=comp_schema,
        vegan=vegan,
        gluten_free=gluten_free,
        sugar_free=sugar_free,
    )
    try:
        dish = await crud.create_dish(db, dish_data, photos)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return dish

@router.get("/{dish_id}", response_model=schemas.DishOut)
async def get_dish(dish_id: int, db: AsyncSession = Depends(get_db)):
    dish = await crud.get_dish(db, dish_id)
    if not dish:
        raise HTTPException(status_code=404, detail="Блюдо не найдено")
    # Формируем состав для ответа
    composition_out = []
    for dp in dish.product_associations:
        composition_out.append({
            "product_id": dp.product_id,
            "product_name": dp.product.name,
            "quantity": dp.quantity
        })
    return {
        "id": dish.id,
        "name": dish.name,
        "photos": json.loads(dish.photos) if dish.photos else [],
        "calories": dish.calories,
        "proteins": dish.proteins,
        "fats": dish.fats,
        "carbohydrates": dish.carbohydrates,
        "serving_size": dish.serving_size,
        "category": dish.category,
        "vegan": dish.vegan,
        "gluten_free": dish.gluten_free,
        "sugar_free": dish.sugar_free,
        "composition": composition_out,
        "created_at": dish.created_at,
        "updated_at": dish.updated_at,
    }

@router.put("/{dish_id}", response_model=schemas.DishOut)
async def update_dish(
    dish_id: int,
    name: Optional[str] = Form(None),
    serving_size: Optional[float] = Form(None),
    category: Optional[DishCategory] = Form(None),
    composition: Optional[str] = Form(None, description="JSON-строка состава"),
    calories: Optional[float] = Form(None),
    proteins: Optional[float] = Form(None),
    fats: Optional[float] = Form(None),
    carbohydrates: Optional[float] = Form(None),
    vegan: Optional[bool] = Form(None),
    gluten_free: Optional[bool] = Form(None),
    sugar_free: Optional[bool] = Form(None),
    photos: List[UploadFile] = File(default=[]),
    db: AsyncSession = Depends(get_db),
):
    update_data_dict = {}
    if name is not None: update_data_dict["name"] = name
    if serving_size is not None: update_data_dict["serving_size"] = serving_size
    if category is not None: update_data_dict["category"] = category
    if composition is not None:
        try:
            comp_list = json.loads(composition)
            comp_schema = [schemas.DishProductIn(**item) for item in comp_list]
            update_data_dict["composition"] = comp_schema
        except Exception as e:
            raise HTTPException(status_code=422, detail=f"Некорректный состав: {e}")
    if calories is not None: update_data_dict["calories"] = calories
    if proteins is not None: update_data_dict["proteins"] = proteins
    if fats is not None: update_data_dict["fats"] = fats
    if carbohydrates is not None: update_data_dict["carbohydrates"] = carbohydrates
    if vegan is not None: update_data_dict["vegan"] = vegan
    if gluten_free is not None: update_data_dict["gluten_free"] = gluten_free
    if sugar_free is not None: update_data_dict["sugar_free"] = sugar_free

    try:
        update_data = schemas.DishUpdate(**update_data_dict)
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))

    dish = await crud.update_dish(db, dish_id, update_data, photos if photos else None)
    if not dish:
        raise HTTPException(status_code=404, detail="Блюдо не найдено")
    # Ответ такой же, как при получении
    return await get_dish(dish_id, db)

@router.delete("/{dish_id}")
async def delete_dish(dish_id: int, db: AsyncSession = Depends(get_db)):
    success = await crud.delete_dish(db, dish_id)
    if not success:
        raise HTTPException(status_code=404, detail="Блюдо не найдено")
    return {"detail": "Блюдо удалено"}

@router.get("/", response_model=List[schemas.DishOut])
async def list_dishes(
    category: Optional[DishCategory] = None,
    vegan: Optional[bool] = None,
    gluten_free: Optional[bool] = None,
    sugar_free: Optional[bool] = None,
    search: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    dishes = await crud.get_dishes(db, category=category, vegan=vegan,
                                   gluten_free=gluten_free, sugar_free=sugar_free, search=search)
    result = []
    for dish in dishes:
        # Подгружаем состав
        dish_full = await crud.get_dish(db, dish.id)
        composition_out = [{
            "product_id": dp.product_id,
            "product_name": dp.product.name,
            "quantity": dp.quantity
        } for dp in dish_full.product_associations]
        result.append({
            "id": dish_full.id,
            "name": dish_full.name,
            "photos": json.loads(dish_full.photos) if dish_full.photos else [],
            "calories": dish_full.calories,
            "proteins": dish_full.proteins,
            "fats": dish_full.fats,
            "carbohydrates": dish_full.carbohydrates,
            "serving_size": dish_full.serving_size,
            "category": dish_full.category,
            "vegan": dish_full.vegan,
            "gluten_free": dish_full.gluten_free,
            "sugar_free": dish_full.sugar_free,
            "composition": composition_out,
            "created_at": dish_full.created_at,
            "updated_at": dish_full.updated_at,
        })
    return result

@router.delete("/{dish_id}/photos/{photo_index}")
async def delete_dish_photo_endpoint(dish_id: int, photo_index: int, db: AsyncSession = Depends(get_db)):
    success = await crud.remove_dish_photo(db, dish_id, photo_index)
    if not success:
        raise HTTPException(status_code=404, detail="Фото не найдено")
    return {"status": "ok"}