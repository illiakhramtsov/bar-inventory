from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Item(Base):
    """Позиція бару (пляшка певного напою)."""

    __tablename__ = "items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False, default="other")
    volume_ml: Mapped[float] = mapped_column(Float, nullable=False)
    full_weight_g: Mapped[float] = mapped_column(Float, nullable=False)
    empty_weight_g: Mapped[float] = mapped_column(Float, nullable=False)
    min_stock_ml: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    weighings: Mapped[list["Weighing"]] = relationship(
        back_populates="item",
        cascade="all, delete-orphan",
        order_by="Weighing.id",
    )


class Weighing(Base):
    """Результат зважування пляшки під час інвентаризації."""

    __tablename__ = "weighings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True)
    weight_g: Mapped[float] = mapped_column(Float, nullable=False)
    remaining_ml: Mapped[float] = mapped_column(Float, nullable=False)
    counted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    item: Mapped[Item] = relationship(back_populates="weighings")
