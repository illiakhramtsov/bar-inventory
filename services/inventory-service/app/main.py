import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import crud, schemas
from app.config import Settings, get_settings
from app.database import Database

logger = logging.getLogger("inventory-service")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    database = Database(settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        database.create_all()
        if settings.seed_demo_data:
            with database.session_factory() as db:
                added = crud.seed_demo_data(db)
                logger.info("Demo data seeded: %s items", added)
        yield
        database.engine.dispose()

    app = FastAPI(title="Bar Inventory — inventory-service", version="1.0.0", lifespan=lifespan)
    app.state.database = database

    def get_db(request: Request):
        yield from request.app.state.database.session()

    @app.exception_handler(crud.ItemNotFoundError)
    async def item_not_found_handler(_: Request, exc: crud.ItemNotFoundError):
        return JSONResponse(status_code=404, content={"detail": f"Item {exc.args[0]} not found"})

    @app.exception_handler(crud.DuplicateItemNameError)
    async def duplicate_handler(_: Request, exc: crud.DuplicateItemNameError):
        return JSONResponse(status_code=409, content={"detail": f"Item '{exc.args[0]}' already exists"})

    @app.get("/health", response_model=schemas.HealthRead)
    def health(db: Session = Depends(get_db)):
        try:
            db.execute(text("SELECT 1"))
        except Exception as exc:  # БД недоступна — сервіс нездоровий
            logger.error("Database health check failed: %s", exc)
            raise HTTPException(status_code=503, detail="database unavailable") from exc
        return schemas.HealthRead(status="ok", service=settings.app_name, database="up")

    @app.get("/api/items", response_model=list[schemas.ItemRead])
    def list_items(db: Session = Depends(get_db)):
        return [crud.to_read(item) for item in crud.list_items(db)]

    @app.post("/api/items", response_model=schemas.ItemRead, status_code=status.HTTP_201_CREATED)
    def create_item(payload: schemas.ItemCreate, db: Session = Depends(get_db)):
        return crud.to_read(crud.create_item(db, payload))

    @app.get("/api/items/{item_id}", response_model=schemas.ItemRead)
    def get_item(item_id: int, db: Session = Depends(get_db)):
        return crud.to_read(crud.get_item(db, item_id))

    @app.put("/api/items/{item_id}", response_model=schemas.ItemRead)
    def update_item(item_id: int, payload: schemas.ItemUpdate, db: Session = Depends(get_db)):
        return crud.to_read(crud.update_item(db, item_id, payload))

    @app.delete("/api/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_item(item_id: int, db: Session = Depends(get_db)):
        crud.delete_item(db, item_id)

    @app.post(
        "/api/items/{item_id}/weighings",
        response_model=schemas.WeighingRead,
        status_code=status.HTTP_201_CREATED,
    )
    def add_weighing(item_id: int, payload: schemas.WeighingCreate, db: Session = Depends(get_db)):
        return crud.add_weighing(db, item_id, payload)

    @app.get("/api/items/{item_id}/weighings", response_model=list[schemas.WeighingRead])
    def list_weighings(item_id: int, db: Session = Depends(get_db)):
        return crud.list_weighings(db, item_id)

    return app


app = create_app()
