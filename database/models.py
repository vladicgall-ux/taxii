import enum
from datetime import datetime

from sqlalchemy import (
    BigInteger, String, Float, Boolean, Integer, DateTime, ForeignKey, Enum
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Role(str, enum.Enum):
    CLIENT = "client"
    DRIVER = "driver"


class OrderStatus(str, enum.Enum):
    SEARCHING = "searching"       # ищем водителя
    ACCEPTED = "accepted"         # водитель принял, едет к клиенту
    ARRIVED = "arrived"           # водитель на месте
    IN_PROGRESS = "in_progress"   # поездка началась
    COMPLETED = "completed"       # завершена
    CANCELLED = "cancelled"       # отменена


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    role: Mapped[Role] = mapped_column(Enum(Role), nullable=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=True)
    phone: Mapped[str] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    driver_profile: Mapped["Driver"] = relationship(back_populates="user", uselist=False)


class Driver(Base):
    __tablename__ = "drivers"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)

    car_model: Mapped[str] = mapped_column(String(255), nullable=True)
    car_plate: Mapped[str] = mapped_column(String(32), nullable=True)

    is_online: Mapped[bool] = mapped_column(Boolean, default=False)
    is_busy: Mapped[bool] = mapped_column(Boolean, default=False)

    current_lat: Mapped[float] = mapped_column(Float, nullable=True)
    current_lon: Mapped[float] = mapped_column(Float, nullable=True)

    rating_sum: Mapped[int] = mapped_column(Integer, default=0)
    rating_count: Mapped[int] = mapped_column(Integer, default=0)

    user: Mapped["User"] = relationship(back_populates="driver_profile")

    @property
    def rating(self) -> float:
        if self.rating_count == 0:
            return 5.0
        return round(self.rating_sum / self.rating_count, 1)


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    driver_id: Mapped[int] = mapped_column(ForeignKey("drivers.id"), nullable=True)

    pickup_lat: Mapped[float] = mapped_column(Float)
    pickup_lon: Mapped[float] = mapped_column(Float)
    dest_lat: Mapped[float] = mapped_column(Float, nullable=True)
    dest_lon: Mapped[float] = mapped_column(Float, nullable=True)
    dest_address: Mapped[str] = mapped_column(String(500), nullable=True)

    distance_km: Mapped[float] = mapped_column(Float, nullable=True)
    price: Mapped[float] = mapped_column(Float, nullable=True)

    status: Mapped[OrderStatus] = mapped_column(Enum(OrderStatus), default=OrderStatus.SEARCHING)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)


class LiveShare(Base):
    """Связка: чья live-геолокация (source) транслируется кому (target),
    чтобы при получении edited_message обновлять нужное сообщение через edit_message_live_location."""
    __tablename__ = "live_shares"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"))

    source_telegram_id: Mapped[int] = mapped_column(BigInteger)   # кто транслирует (водитель или клиент)
    source_message_id: Mapped[int] = mapped_column(BigInteger)    # id исходного сообщения с локацией

    target_chat_id: Mapped[int] = mapped_column(BigInteger)       # кому транслируем
    target_message_id: Mapped[int] = mapped_column(BigInteger)    # id пересланного send_location у получателя

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Rating(Base):
    __tablename__ = "ratings"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"))
    driver_id: Mapped[int] = mapped_column(ForeignKey("drivers.id"))
    stars: Mapped[int] = mapped_column(Integer)
    comment: Mapped[str] = mapped_column(String(500), nullable=True)
