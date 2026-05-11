import json
import shutil
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy import delete, func
from app.models import Product, Dish, DishProduct, ProductCategory, DishCategory
from app.schemas import ProductCreate, ProductUpdate, DishCreate, DishUpdate
from fastapi import UploadFile
import os

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# ---------- Фото ----------
async def save_photos(files: Optional[List[UploadFile]]) -> List[str]:
    if not files:
        return []
    paths = []
    for file in files[:5]:  # максимум 5
        filename = f"{os.urandom(8).hex()}_{file.filename}"
        filepath = os.path.join(UPLOAD_DIR, filename)
        with open(filepath, "wb") as buffer:
            buffer.write(await file.read())
        paths.append(f"/static/{filename}")
    return paths

def delete_photos(urls: Optional[List[str]]):
    if not urls:
        return
    for url in urls:
        filename = url.split("/")[-1]
        filepath = os.path.join(UPLOAD_DIR, filename)
        if os.path.exists(filepath):
            os.remove(filepath)

# ---------- Продукты ----------
async def create_product(db: AsyncSession, product_data: ProductCreate, photos: Optional[List[UploadFile]]):
    photo_urls = await save_photos(photos) if photos else []
    product = Product(
        name=product_data.name,
        photos=json.dumps(photo_urls),
        calories=product_data.calories,
        proteins=product_data.proteins,
        fats=product_data.fats,
        carbohydrates=product_data.carbohydrates,
        composition=product_data.composition,
        category=product_data.category,
        cooking_required=product_data.cooking_required,
        vegan=product_data.vegan,
        gluten_free=product_data.gluten_free,
        sugar_free=product_data.sugar_free,
    )
    db.add(product)
    await db.commit()
    await db.refresh(product)
    return product

async def get_product(db: AsyncSession, product_id: int):
    result = await db.execute(select(Product).where(Product.id == product_id))
    return result.scalar_one_or_none()

async def update_product(db: AsyncSession, product_id: int, update_data: ProductUpdate, photos: Optional[List[UploadFile]]):
    product = await get_product(db, product_id)
    if not product:
        return None

    update_dict = update_data.dict(exclude_unset=True)

    if photos[0].filename:
        old_photos = json.loads(product.photos) if product.photos else []
        # Сохраняем новые
        new_photos = await save_photos(photos)
        # Объединяем: старые + новые, проверяем лимит 5 фото
        combined = old_photos + new_photos
        if len(combined) > 5:
            # Удаляем лишние (на всякий случай) или можно выбросить ошибку
            combined = combined[:5]
        product.photos = json.dumps(combined)

    for key, value in update_dict.items():
        setattr(product, key, value)
    await db.commit()
    await db.refresh(product)
    return product

async def delete_product(db: AsyncSession, product_id: int):
    product = await get_product(db, product_id)
    if not product:
        return None, None
    # Проверяем, используется ли продукт в составе блюд
    stmt = select(DishProduct).where(DishProduct.product_id == product_id)
    result = await db.execute(stmt)
    usages = result.scalars().all()
    if usages:
        # Собираем идентификаторы блюд
        dish_ids = list(set([u.dish_id for u in usages]))
        # Получаем названия блюд
        dishes_stmt = select(Dish).where(Dish.id.in_(dish_ids))
        dishes_result = await db.execute(dishes_stmt)
        dishes = dishes_result.scalars().all()
        dish_names = [d.name for d in dishes]
        return False, dish_names  # нельзя удалить, возвращаем названия

    # Удаляем продукт
    old_photos = json.loads(product.photos) if product.photos else []
    delete_photos(old_photos)
    await db.delete(product)
    await db.commit()
    return True, None

async def get_products(
    db: AsyncSession,
    category: Optional[ProductCategory] = None,
    cooking_required: Optional[str] = None,
    vegan: Optional[bool] = None,
    gluten_free: Optional[bool] = None,
    sugar_free: Optional[bool] = None,
    search: Optional[str] = None,
    sort_by: Optional[str] = None
):
    query = select(Product)
    if category:
        query = query.where(Product.category == category)
    if cooking_required:
        query = query.where(Product.cooking_required == cooking_required)
    if vegan is not None:
        query = query.where(Product.vegan == vegan)
    if gluten_free is not None:
        query = query.where(Product.gluten_free == gluten_free)
    if sugar_free is not None:
        query = query.where(Product.sugar_free == sugar_free)
    if search:
        query = query.where(func.lower(Product.name).like(f"%{search.lower()}%"))
    # Сортировка
    if sort_by == "name":
        query = query.order_by(Product.name.asc())
    elif sort_by == "calories":
        query = query.order_by(Product.calories.asc())
    elif sort_by == "proteins":
        query = query.order_by(Product.proteins.asc())
    elif sort_by == "fats":
        query = query.order_by(Product.fats.asc())
    elif sort_by == "carbohydrates":
        query = query.order_by(Product.carbohydrates.asc())

    result = await db.execute(query)
    return result.scalars().all()

# ---------- Блюда ----------
def extract_macro_and_category(name: str, explicit_category: Optional[DishCategory]):
    macro_map = {
        "!десерт": DishCategory.dessert,
        "!первое": DishCategory.first,
        "!второе": DishCategory.second,
        "!напиток": DishCategory.drink,
        "!салат": DishCategory.salad,
        "!суп": DishCategory.soup,
        "!перекус": DishCategory.snack,
    }
    cleaned_name = name
    detected_category = None
    for macro, cat in macro_map.items():
        if macro in name.lower():
            detected_category = cat
            # Удаляем макрос (учитываем регистр оригинала)
            import re
            cleaned_name = re.sub(re.escape(macro), "", name, flags=re.IGNORECASE).strip()
            break  # только первый макрос

    # Если категория передана явно – используем её, иначе обнаруженную
    final_category = explicit_category or detected_category
    return cleaned_name, final_category

async def calculate_nutrition(db: AsyncSession, composition: List[dict]):
    calories, proteins, fats, carbs = 0.0, 0.0, 0.0, 0.0
    for item in composition:
        product = await get_product(db, item["product_id"])
        if not product:
            raise ValueError(f"Продукт с id {item['product_id']} не найден")
        qty = item["quantity"]
        calories += product.calories * qty / 100
        proteins += product.proteins * qty / 100
        fats += product.fats * qty / 100
        carbs += product.carbohydrates * qty / 100
    return round(calories, 2), round(proteins, 2), round(fats, 2), round(carbs, 2)

def can_set_flags(product_list: List[Product]):
    """Возвращает доступные флаги для блюда на основе продуктов"""
    if not product_list:
        return False, False, False
    vegan = all(p.vegan for p in product_list)
    gluten_free = all(p.gluten_free for p in product_list)
    sugar_free = all(p.sugar_free for p in product_list)
    return vegan, gluten_free, sugar_free

from sqlalchemy.orm import selectinload

async def create_dish(db: AsyncSession, dish_data: DishCreate, photos: Optional[List[UploadFile]]):
    # Расчёт КБЖУ
    comp = [item.dict() for item in dish_data.composition]
    calc_cal, calc_prot, calc_fat, calc_carb = await calculate_nutrition(db, comp)

    # Обработка макроса в названии и категории
    clean_name, final_category = extract_macro_and_category(dish_data.name, dish_data.category)
    if final_category is None:
        raise ValueError("Категория блюда не задана (ни макросом, ни явно)")

    # Сохранение фото
    photo_urls = await save_photos(photos) if photos else []

    # Получаем продукты, чтобы проверить флаги
    product_ids = [item["product_id"] for item in comp]
    stmt = select(Product).where(Product.id.in_(product_ids))
    result = await db.execute(stmt)
    products = result.scalars().all()
    avail_vegan, avail_gluten, avail_sugar = can_set_flags(products)

    # Устанавливаем флаги только если доступны
    vegan = dish_data.vegan and avail_vegan
    gluten_free = dish_data.gluten_free and avail_gluten
    sugar_free = dish_data.sugar_free and avail_sugar

    dish = Dish(
        name=clean_name,
        photos=json.dumps(photo_urls),
        calories=calc_cal,
        proteins=calc_prot,
        fats=calc_fat,
        carbohydrates=calc_carb,
        serving_size=dish_data.serving_size,
        category=final_category,
        vegan=vegan,
        gluten_free=gluten_free,
        sugar_free=sugar_free,
    )
    db.add(dish)
    await db.flush()  # чтобы получить dish.id

    # Состав
    for item in comp:
        dp = DishProduct(dish_id=dish.id, product_id=item["product_id"], quantity=item["quantity"])
        db.add(dp)

    await db.commit()

    # 🔧 Загружаем блюдо заново с EAGER LOADING продуктами
    stmt = (
        select(Dish)
        .where(Dish.id == dish.id)
        .options(selectinload(Dish.product_associations).selectinload(DishProduct.product))
    )
    result = await db.execute(stmt)
    dish = result.scalar_one()

    return dish

from sqlalchemy.orm import selectinload

async def get_dishes(
    db: AsyncSession,
    category: Optional[DishCategory] = None,
    vegan: Optional[bool] = None,
    gluten_free: Optional[bool] = None,
    sugar_free: Optional[bool] = None,
    search: Optional[str] = None,
):
    query = select(Dish).options(
        selectinload(Dish.product_associations).selectinload(DishProduct.product)
    )
    if category:
        query = query.where(Dish.category == category)
    if vegan is not None:
        query = query.where(Dish.vegan == vegan)
    if gluten_free is not None:
        query = query.where(Dish.gluten_free == gluten_free)
    if sugar_free is not None:
        query = query.where(Dish.sugar_free == sugar_free)
    if search:
        query = query.where(func.lower(Dish.name).like(f"%{search.lower()}%"))
    result = await db.execute(query)
    return result.scalars().all()

from sqlalchemy.orm import selectinload

async def get_dish(db: AsyncSession, dish_id: int):
    result = await db.execute(
        select(Dish)
        .where(Dish.id == dish_id)
        .options(
            selectinload(Dish.product_associations)
            .selectinload(DishProduct.product)  # Загружаем и сам продукт
        )
    )
    return result.scalar_one_or_none()

async def update_dish(db: AsyncSession, dish_id: int, update_data: DishUpdate, photos: Optional[List[UploadFile]]):
    dish = await get_dish(db, dish_id)
    if not dish:
        return None

    update_dict = update_data.dict(exclude_unset=True)

    # Обработка фото
    if photos[0].filename:
        old_photos = json.loads(dish.photos) if dish.photos else []
        new_photos = await save_photos(photos)
        combined = old_photos + new_photos
        if len(combined) > 5:
            combined = combined[:5]
        dish.photos = json.dumps(combined)

    # Обработка названия и макроса (если меняется название и/или категория)
    new_name = update_dict.get("name", dish.name)
    explicit_cat = update_dict.get("category", dish.category)
    clean_name, final_category = extract_macro_and_category(new_name, explicit_cat)
    if final_category is None:
        raise ValueError("Категория блюда не определена")
    dish.name = clean_name
    dish.category = final_category

    # Состав: если передан – пересчитываем КБЖУ, если не переопределены вручную
    if "composition" in update_dict:
        comp = [item.dict() for item in update_data.composition]
        # Удаляем старые связи
        await db.execute(delete(DishProduct).where(DishProduct.dish_id == dish_id))
        for item in comp:
            dp = DishProduct(dish_id=dish_id, product_id=item["product_id"], quantity=item["quantity"])
            db.add(dp)
        # Пересчитываем КБЖУ
        calc_cal, calc_prot, calc_fat, calc_carb = await calculate_nutrition(db, comp)
        # Если пользователь не передал новые значения КБЖУ – используем расчётные
        if "calories" not in update_dict:
            dish.calories = calc_cal
        if "proteins" not in update_dict:
            dish.proteins = calc_prot
        if "fats" not in update_dict:
            dish.fats = calc_fat
        if "carbohydrates" not in update_dict:
            dish.carbohydrates = calc_carb

        # Пересчёт доступных флагов
        product_ids = [item["product_id"] for item in comp]
        stmt = select(Product).where(Product.id.in_(product_ids))
        result = await db.execute(stmt)
        products = result.scalars().all()
        avail_vegan, avail_gluten, avail_sugar = can_set_flags(products)
        # Если флаг передан в запросе – ставим, но только если доступен
        if "vegan" in update_dict:
            dish.vegan = update_dict["vegan"] and avail_vegan
        else:
            # если не передавался, но ранее был True, а теперь недоступен – снимаем
            if dish.vegan and not avail_vegan:
                dish.vegan = False
        if "gluten_free" in update_dict:
            dish.gluten_free = update_dict["gluten_free"] and avail_gluten
        else:
            if dish.gluten_free and not avail_gluten:
                dish.gluten_free = False
        if "sugar_free" in update_dict:
            dish.sugar_free = update_dict["sugar_free"] and avail_sugar
        else:
            if dish.sugar_free and not avail_sugar:
                dish.sugar_free = False

    # Применяем остальные поля
    for key, value in update_dict.items():
        if key not in ("photos", "name", "category", "composition", "calories", "proteins", "fats", "carbohydrates",
                       "vegan", "gluten_free", "sugar_free"):
            setattr(dish, key, value)

    await db.commit()
    # 🔧 Загружаем обновлённое блюдо с EAGER LOADING
    stmt = (
        select(Dish)
        .where(Dish.id == dish_id)
        .options(selectinload(Dish.product_associations).selectinload(DishProduct.product))
    )
    result = await db.execute(stmt)
    dish = result.scalar_one()

    return dish

async def delete_dish(db: AsyncSession, dish_id: int):
    dish = await get_dish(db, dish_id)
    if not dish:
        return False
    old_photos = json.loads(dish.photos) if dish.photos else []
    delete_photos(old_photos)
    await db.delete(dish)
    await db.commit()
    return True

async def remove_product_photo(db: AsyncSession, product_id: int, photo_index: int) -> bool:
    product = await get_product(db, product_id)
    if not product:
        return False
    photos = json.loads(product.photos) if product.photos else []
    if 0 <= photo_index < len(photos):
        delete_photos([photos[photo_index]])
        del photos[photo_index]
        product.photos = json.dumps(photos) if photos else None
        await db.commit()
        return True
    return False

async def remove_dish_photo(db: AsyncSession, dish_id: int, photo_index: int) -> bool:
    dish = await get_dish(db, dish_id)
    if not dish:
        return False
    photos = json.loads(dish.photos) if dish.photos else []
    if 0 <= photo_index < len(photos):
        delete_photos([photos[photo_index]])
        del photos[photo_index]
        dish.photos = json.dumps(photos) if photos else None
        await db.commit()
        return True
    return False

# async def get_dishes(
#     db: AsyncSession,
#     category: Optional[DishCategory] = None,
#     vegan: Optional[bool] = None,
#     gluten_free: Optional[bool] = None,
#     sugar_free: Optional[bool] = None,
#     search: Optional[str] = None,
# ):
#     query = select(Dish)
#     if category:
#         query = query.where(Dish.category == category)
#     if vegan is not None:
#         query = query.where(Dish.vegan == vegan)
#     if gluten_free is not None:
#         query = query.where(Dish.gluten_free == gluten_free)
#     if sugar_free is not None:
#         query = query.where(Dish.sugar_free == sugar_free)
#     if search:
#         query = query.where(Dish.name.ilike(f"%{search}%"))
#     result = await db.execute(query)
#     return result.scalars().all()