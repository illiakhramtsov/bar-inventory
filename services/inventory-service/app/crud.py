from sqlalchemy import select
from sqlalchemy.orm import Session

from app import calculations, models, schemas


class ItemNotFoundError(Exception):
    pass


class DuplicateItemNameError(Exception):
    pass


def to_read(item: models.Item) -> schemas.ItemRead:
    """Перетворює модель на схему відповіді з урахуванням останнього зважування."""
    data = schemas.ItemRead.model_validate(item)
    if item.weighings:
        last = item.weighings[-1]
        data.remaining_ml = last.remaining_ml
        data.fill_percent = calculations.fill_percent(last.remaining_ml, item.volume_ml)
        data.last_counted_at = last.counted_at
    return data


def list_items(db: Session) -> list[models.Item]:
    return list(db.scalars(select(models.Item).order_by(models.Item.id)))


def get_item(db: Session, item_id: int) -> models.Item:
    item = db.get(models.Item, item_id)
    if item is None:
        raise ItemNotFoundError(item_id)
    return item


def _ensure_unique_name(db: Session, name: str, exclude_id: int | None = None) -> None:
    stmt = select(models.Item).where(models.Item.name == name)
    existing = db.scalars(stmt).first()
    if existing is not None and existing.id != exclude_id:
        raise DuplicateItemNameError(name)


def create_item(db: Session, payload: schemas.ItemCreate) -> models.Item:
    _ensure_unique_name(db, payload.name)
    item = models.Item(**payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_item(db: Session, item_id: int, payload: schemas.ItemUpdate) -> models.Item:
    item = get_item(db, item_id)
    _ensure_unique_name(db, payload.name, exclude_id=item_id)
    for field, value in payload.model_dump().items():
        setattr(item, field, value)
    # Після зміни параметрів пляшки перераховуємо залишки в історії зважувань.
    for weighing in item.weighings:
        weighing.remaining_ml = calculations.remaining_volume_ml(
            weighing.weight_g, item.full_weight_g, item.empty_weight_g, item.volume_ml
        )
    db.commit()
    db.refresh(item)
    return item


def delete_item(db: Session, item_id: int) -> None:
    item = get_item(db, item_id)
    db.delete(item)
    db.commit()


def add_weighing(db: Session, item_id: int, payload: schemas.WeighingCreate) -> models.Weighing:
    item = get_item(db, item_id)
    remaining = calculations.remaining_volume_ml(
        payload.weight_g, item.full_weight_g, item.empty_weight_g, item.volume_ml
    )
    weighing = models.Weighing(item_id=item.id, weight_g=payload.weight_g, remaining_ml=remaining)
    db.add(weighing)
    db.commit()
    db.refresh(weighing)
    return weighing


def list_weighings(db: Session, item_id: int) -> list[models.Weighing]:
    item = get_item(db, item_id)
    return list(item.weighings)


DEMO_ITEMS = [
    # name, category, volume_ml, full_weight_g, empty_weight_g, min_stock_ml, current_weight_g
    ("Jameson 0.7", "whiskey", 700, 1180, 520, 300, 760),
    ("Bacardi Carta Blanca 1.0", "rum", 1000, 1560, 610, 400, 1450),
    ("Finlandia 0.5", "vodka", 500, 870, 400, 250, 470),
    ("Martini Bianco 1.0", "vermouth", 1000, 1620, 590, 300, 1100),
    ("Beefeater 0.7", "gin", 700, 1150, 510, 300, 640),
]


def seed_demo_data(db: Session) -> int:
    """Заповнює БД демо-даними, якщо таблиця позицій порожня. Повертає кількість доданих позицій."""
    if db.scalars(select(models.Item)).first() is not None:
        return 0
    for name, category, volume, full_w, empty_w, min_stock, current_w in DEMO_ITEMS:
        item = models.Item(
            name=name,
            category=category,
            volume_ml=volume,
            full_weight_g=full_w,
            empty_weight_g=empty_w,
            min_stock_ml=min_stock,
        )
        db.add(item)
        db.flush()
        db.add(
            models.Weighing(
                item_id=item.id,
                weight_g=current_w,
                remaining_ml=calculations.remaining_volume_ml(current_w, full_w, empty_w, volume),
            )
        )
    db.commit()
    return len(DEMO_ITEMS)
