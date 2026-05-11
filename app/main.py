from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from app.database import engine, Base
from app.routers import products, dishes, web

app = FastAPI(title="Книга рецептов")

templates = Jinja2Templates(directory="app/templates")

@app.on_event("startup")
async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

app.mount("/static", StaticFiles(directory="uploads"), name="static")
app.include_router(products.router)
app.include_router(dishes.router)
app.include_router(web.router)