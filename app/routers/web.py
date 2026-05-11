from fastapi import APIRouter, Request, Depends, Form, UploadFile, File, HTTPException, status
from fastapi.responses import RedirectResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from app.database import async_session
from app import crud, schemas
from app.models import ProductCategory, DishCategory, CookingRequirement
import json

router = APIRouter(prefix="/web", tags=["web"])
templates = Jinja2Templates(directory="app/templates")

async def get_db():
    async with async_session() as session:
        yield session

# --------------------- Вспомогательные функции ---------------------

def product_to_dict(product):
    """Преобразует ORM-объект Product в словарь для шаблонов."""
    photos = json.loads(product.photos) if product.photos else []
    return {
        "id": product.id,
        "name": product.name,
        "calories": product.calories,
        "proteins": product.proteins,
        "fats": product.fats,
        "carbohydrates": product.carbohydrates,
        "composition": product.composition,
        "category": product.category.value if isinstance(product.category, ProductCategory) else product.category,
        "cooking_required": product.cooking_required.value if isinstance(product.cooking_required, CookingRequirement) else product.cooking_required,
        "vegan": product.vegan,
        "gluten_free": product.gluten_free,
        "sugar_free": product.sugar_free,
        "created_at": product.created_at,
        "updated_at": product.updated_at,
        "photos": photos
    }

def dish_to_dict(dish):
    """Преобразует ORM-объект Dish в словарь для шаблонов."""
    photos = json.loads(dish.photos) if dish.photos else []
    composition_out = [{
        "product_id": dp.product_id,
        "product_name": dp.product.name,
        "quantity": dp.quantity
    } for dp in dish.product_associations]
    return {
        "id": dish.id,
        "name": dish.name,
        "calories": dish.calories,
        "proteins": dish.proteins,
        "fats": dish.fats,
        "carbohydrates": dish.carbohydrates,
        "serving_size": dish.serving_size,
        "category": dish.category.value if isinstance(dish.category, DishCategory) else dish.category,
        "vegan": dish.vegan,
        "gluten_free": dish.gluten_free,
        "sugar_free": dish.sugar_free,
        "created_at": dish.created_at,
        "updated_at": dish.updated_at,
        "photos": photos,
        "composition": composition_out
    }

# ===================== ПРОДУКТЫ =====================

@router.get("/products", response_class=HTMLResponse)
async def list_products(
    request: Request,
    category: Optional[str] = None,
    cooking_required: Optional[str] = None,
    vegan: Optional[str] = None,
    gluten_free: Optional[str] = None,
    sugar_free: Optional[str] = None,
    search: Optional[str] = None,
    sort_by: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    vegan_bool = vegan == "true" if vegan else None
    gluten_free_bool = gluten_free == "true" if gluten_free else None
    sugar_free_bool = sugar_free == "true" if sugar_free else None

    products_orm = await crud.get_products(
        db,
        category=category,
        cooking_required=cooking_required,
        vegan=vegan_bool,
        gluten_free=gluten_free_bool,
        sugar_free=sugar_free_bool,
        search=search,
        sort_by=sort_by
    )
    products_list = [product_to_dict(p) for p in products_orm]
    return templates.TemplateResponse(
        request=request,
        name="products/list.html",
        context={
            "products": products_list,
            "category": category,
            "cooking_required": cooking_required,
            "vegan": vegan,
            "gluten_free": gluten_free,
            "sugar_free": sugar_free,
            "search": search,
            "sort_by": sort_by
        }
    )

@router.get("/products/create", response_class=HTMLResponse)
async def create_product_form(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="products/form.html",
        context={
            "is_edit": False,
            "values": {},
            "photos": []
        }
    )

@router.post("/products/create", response_class=HTMLResponse)
async def create_product_submit(
    request: Request,
    name: str = Form(...),
    calories: float = Form(...),
    proteins: float = Form(...),
    fats: float = Form(...),
    carbohydrates: float = Form(...),
    category: str = Form(...),
    cooking_required: str = Form(...),
    composition: Optional[str] = Form(None),
    vegan: bool = Form(False),
    gluten_free: bool = Form(False),
    sugar_free: bool = Form(False),
    photos: List[UploadFile] = File(default=[]),
    db: AsyncSession = Depends(get_db)
):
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
        await crud.create_product(db, product_data, photos)
        return RedirectResponse("/web/products", status_code=status.HTTP_303_SEE_OTHER)
    except Exception as e:
        return templates.TemplateResponse(
            request=request,
            name="products/form.html",
            context={
                "is_edit": False,
                "values": {
                    "name": name,
                    "calories": calories,
                    "proteins": proteins,
                    "fats": fats,
                    "carbohydrates": carbohydrates,
                    "category": category,
                    "cooking_required": cooking_required,
                    "composition": composition,
                    "vegan": vegan,
                    "gluten_free": gluten_free,
                    "sugar_free": sugar_free
                },
                "photos": [],
                "error": str(e)
            },
            status_code=400
        )

@router.get("/products/{product_id}", response_class=HTMLResponse)
async def product_detail(product_id: int, request: Request, db: AsyncSession = Depends(get_db)):
    product_orm = await crud.get_product(db, product_id)
    if not product_orm:
        raise HTTPException(404, detail="Продукт не найден")
    product = product_to_dict(product_orm)
    return templates.TemplateResponse(
        request=request,
        name="products/detail.html",
        context={"product": product}
    )

@router.get("/products/{product_id}/edit", response_class=HTMLResponse)
async def product_edit_form(product_id: int, request: Request, db: AsyncSession = Depends(get_db)):
    product_orm = await crud.get_product(db, product_id)
    if not product_orm:
        raise HTTPException(404, detail="Продукт не найден")
    product = product_to_dict(product_orm)
    return templates.TemplateResponse(
        request=request,
        name="products/form.html",
        context={
            "is_edit": True,
            "values": product,
            "photos": product["photos"]
        }
    )

@router.post("/products/{product_id}/edit", response_class=HTMLResponse)
async def product_edit_submit(
    product_id: int,
    request: Request,
    name: Optional[str] = Form(None),
    calories: Optional[float] = Form(None),
    proteins: Optional[float] = Form(None),
    fats: Optional[float] = Form(None),
    carbohydrates: Optional[float] = Form(None),
    category: Optional[str] = Form(None),
    cooking_required: Optional[str] = Form(None),
    composition: Optional[str] = Form(None),
    vegan: Optional[bool] = Form(None),
    gluten_free: Optional[bool] = Form(None),
    sugar_free: Optional[bool] = Form(None),
    photos: List[UploadFile] = File(default=[]),
    db: AsyncSession = Depends(get_db)
):
    try:
        update_data = schemas.ProductUpdate(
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
        await crud.update_product(db, product_id, update_data, photos if photos else None)
        return RedirectResponse(f"/web/products/{product_id}", status_code=303)
    except Exception as e:
        product_orm = await crud.get_product(db, product_id)
        product = product_to_dict(product_orm)
        return templates.TemplateResponse(
            request=request,
            name="products/form.html",
            context={
                "is_edit": True,
                "values": product,
                "photos": product["photos"],
                "error": str(e)
            },
            status_code=400
        )

@router.post("/products/{product_id}/delete", response_class=HTMLResponse)
async def product_delete(product_id: int, request: Request, db: AsyncSession = Depends(get_db)):
    success, blocking_dishes = await crud.delete_product(db, product_id)
    if success:
        return RedirectResponse("/web/products", status_code=303)
    error_msg = f"Невозможно удалить: продукт используется в блюдах: {', '.join(blocking_dishes)}"
    product_orm = await crud.get_product(db, product_id)
    product = product_to_dict(product_orm)
    return templates.TemplateResponse(
        request=request,
        name="products/detail.html",
        context={
            "product": product,
            "error": error_msg
        },
        status_code=400
    )

# ===================== БЛЮДА =====================

@router.get("/dishes", response_class=HTMLResponse)
async def list_dishes(
    request: Request,
    category: Optional[str] = None,
    vegan: Optional[str] = None,
    gluten_free: Optional[str] = None,
    sugar_free: Optional[str] = None,
    search: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    vegan_bool = vegan == "true" if vegan else None
    gluten_free_bool = gluten_free == "true" if gluten_free else None
    sugar_free_bool = sugar_free == "true" if sugar_free else None

    dishes_orm = await crud.get_dishes(db, category=category, vegan=vegan_bool,
                                       gluten_free=gluten_free_bool, sugar_free=sugar_free_bool, search=search)
    dishes_list = [dish_to_dict(d) for d in dishes_orm]
    return templates.TemplateResponse(
        request=request,
        name="dishes/list.html",
        context={
            "dishes": dishes_list,
            "category": category,
            "vegan": vegan,
            "gluten_free": gluten_free,
            "sugar_free": sugar_free,
            "search": search
        }
    )

@router.get("/dishes/create", response_class=HTMLResponse)
async def create_dish_form(request: Request, db: AsyncSession = Depends(get_db)):
    products_orm = await crud.get_products(db)
    all_products = [product_to_dict(p) for p in products_orm]
    return templates.TemplateResponse(
        request=request,
        name="dishes/form.html",
        context={
            "is_edit": False,
            "values": {},
            "photos": [],
            "all_products": all_products
        }
    )

@router.post("/dishes/create", response_class=HTMLResponse)
async def create_dish_submit(
    request: Request,
    name: str = Form(...),
    serving_size: float = Form(...),
    category: Optional[str] = Form(None),
    product_ids: List[int] = Form(..., alias="product_id[]"),
    quantities: List[float] = Form(..., alias="quantity[]"),
    calories: Optional[float] = Form(None),
    proteins: Optional[float] = Form(None),
    fats: Optional[float] = Form(None),
    carbohydrates: Optional[float] = Form(None),
    vegan: bool = Form(False),
    gluten_free: bool = Form(False),
    sugar_free: bool = Form(False),
    photos: List[UploadFile] = File(default=[]),
    db: AsyncSession = Depends(get_db)
):
    if len(product_ids) != len(quantities) or len(product_ids) == 0:
        products_orm = await crud.get_products(db)
        all_products = [product_to_dict(p) for p in products_orm]
        return templates.TemplateResponse(
            request=request,
            name="dishes/form.html",
            context={
                "is_edit": False,
                "values": {
                    "name": name,
                    "serving_size": serving_size,
                    "category": category,
                    "vegan": vegan,
                    "gluten_free": gluten_free,
                    "sugar_free": sugar_free
                },
                "all_products": all_products,
                "error": "Необходимо добавить хотя бы один ингредиент, количество полей product_id и quantity должно совпадать.",
                "photos": []
            },
            status_code=400
        )

    composition_list = [{"product_id": pid, "quantity": qty} for pid, qty in zip(product_ids, quantities)]
    try:
        dish_data = schemas.DishCreate(
            name=name,
            serving_size=serving_size,
            category=category if category else None,
            composition=composition_list,
            vegan=vegan,
            gluten_free=gluten_free,
            sugar_free=sugar_free,
        )
        await crud.create_dish(db, dish_data, photos)
        return RedirectResponse("/web/dishes", status_code=303)
    except Exception as e:
        products_orm = await crud.get_products(db)
        all_products = [product_to_dict(p) for p in products_orm]
        return templates.TemplateResponse(
            request=request,
            name="dishes/form.html",
            context={
                "is_edit": False,
                "values": {
                    "name": name,
                    "serving_size": serving_size,
                    "category": category,
                    "vegan": vegan,
                    "gluten_free": gluten_free,
                    "sugar_free": sugar_free
                },
                "all_products": all_products,
                "error": str(e),
                "photos": []
            },
            status_code=400
        )

@router.get("/dishes/{dish_id}", response_class=HTMLResponse)
async def dish_detail(dish_id: int, request: Request, db: AsyncSession = Depends(get_db)):
    dish_orm = await crud.get_dish(db, dish_id)
    if not dish_orm:
        raise HTTPException(404, detail="Блюдо не найдено")
    dish = dish_to_dict(dish_orm)
    return templates.TemplateResponse(
        request=request,
        name="dishes/detail.html",
        context={"dish": dish}
    )

@router.get("/dishes/{dish_id}/edit", response_class=HTMLResponse)
async def dish_edit_form(dish_id: int, request: Request, db: AsyncSession = Depends(get_db)):
    dish_orm = await crud.get_dish(db, dish_id)
    if not dish_orm:
        raise HTTPException(404, detail="Блюдо не найдено")
    dish = dish_to_dict(dish_orm)
    composition_form = [{"product_id": dp.product_id, "quantity": dp.quantity} for dp in dish_orm.product_associations]
    values = {
        "id": dish_orm.id,
        "name": dish["name"],
        "serving_size": dish["serving_size"],
        "category": dish["category"],
        "calories": dish["calories"],
        "proteins": dish["proteins"],
        "fats": dish["fats"],
        "carbohydrates": dish["carbohydrates"],
        "vegan": dish["vegan"],
        "gluten_free": dish["gluten_free"],
        "sugar_free": dish["sugar_free"],
        "composition": composition_form
    }
    products_orm = await crud.get_products(db)
    all_products = [product_to_dict(p) for p in products_orm]
    return templates.TemplateResponse(
        request=request,
        name="dishes/form.html",
        context={
            "is_edit": True,
            "values": values,
            "photos": dish["photos"],
            "all_products": all_products
        }
    )

@router.post("/dishes/{dish_id}/edit", response_class=HTMLResponse)
async def dish_edit_submit(
    dish_id: int,
    request: Request,
    name: Optional[str] = Form(None),
    serving_size: Optional[float] = Form(None),
    category: Optional[str] = Form(None),
    product_ids: Optional[List[int]] = Form(None, alias="product_id[]"),
    quantities: Optional[List[float]] = Form(None, alias="quantity[]"),
    calories: Optional[float] = Form(None),
    proteins: Optional[float] = Form(None),
    fats: Optional[float] = Form(None),
    carbohydrates: Optional[float] = Form(None),
    vegan: Optional[bool] = Form(None),
    gluten_free: Optional[bool] = Form(None),
    sugar_free: Optional[bool] = Form(None),
    photos: List[UploadFile] = File(default=[]),
    db: AsyncSession = Depends(get_db)
):
    try:
        update_data_dict = {}
        if name is not None: update_data_dict["name"] = name
        if serving_size is not None: update_data_dict["serving_size"] = serving_size
        if category is not None: update_data_dict["category"] = category
        if calories is not None: update_data_dict["calories"] = calories
        if proteins is not None: update_data_dict["proteins"] = proteins
        if fats is not None: update_data_dict["fats"] = fats
        if carbohydrates is not None: update_data_dict["carbohydrates"] = carbohydrates
        if vegan is not None: update_data_dict["vegan"] = vegan
        if gluten_free is not None: update_data_dict["gluten_free"] = gluten_free
        if sugar_free is not None: update_data_dict["sugar_free"] = sugar_free

        if product_ids is not None and quantities is not None:
            if len(product_ids) != len(quantities) or len(product_ids) == 0:
                raise ValueError("Состав должен содержать хотя бы один ингредиент, поля product_id и quantity должны совпадать.")
            composition_list = [{"product_id": pid, "quantity": qty} for pid, qty in zip(product_ids, quantities)]
            update_data_dict["composition"] = composition_list

        update_data = schemas.DishUpdate(**update_data_dict)
        await crud.update_dish(db, dish_id, update_data, photos if photos else None)
        return RedirectResponse(f"/web/dishes/{dish_id}", status_code=303)
    except Exception as e:
        dish_orm = await crud.get_dish(db, dish_id)
        dish = dish_to_dict(dish_orm)
        composition_form = [{"product_id": dp.product_id, "quantity": dp.quantity} for dp in dish_orm.product_associations]
        values = {
            "name": dish["name"],
            "serving_size": dish["serving_size"],
            "category": dish["category"],
            "calories": dish["calories"],
            "proteins": dish["proteins"],
            "fats": dish["fats"],
            "carbohydrates": dish["carbohydrates"],
            "vegan": dish["vegan"],
            "gluten_free": dish["gluten_free"],
            "sugar_free": dish["sugar_free"],
            "composition": composition_form
        }
        products_orm = await crud.get_products(db)
        all_products = [product_to_dict(p) for p in products_orm]
        return templates.TemplateResponse(
            request=request,
            name="dishes/form.html",
            context={
                "is_edit": True,
                "values": values,
                "photos": dish["photos"],
                "all_products": all_products,
                "error": str(e)
            },
            status_code=400
        )

@router.post("/dishes/{dish_id}/delete", response_class=HTMLResponse)
async def dish_delete(dish_id: int, request: Request, db: AsyncSession = Depends(get_db)):
    success = await crud.delete_dish(db, dish_id)
    if success:
        return RedirectResponse("/web/dishes", status_code=303)
    else:
        raise HTTPException(404, detail="Блюдо не найдено")