from typing import Optional, Sequence
from pathlib import Path

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy import select

from config import DB_URL, DB_PATH
from database.models import Base, User, Driver, Order, OrderStatus, Role, Rating, LiveShare

# Убеждаемся, что директория для файла БД существует (важно для /app/data на bothost)
Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)

engine = create_async_engine(DB_URL, echo=False)
async_session = async_sessionmaker(engine, expire_on_commit=False)


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


# ---------- Users ----------

async def get_or_create_user(telegram_id: int, full_name: str = None) -> User:
    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == telegram_id))
        user = result.scalar_one_or_none()
        if user is None:
            user = User(telegram_id=telegram_id, full_name=full_name)
            session.add(user)
            await session.commit()
            await session.refresh(user)
        return user


async def set_user_role(telegram_id: int, role: Role) -> None:
    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == telegram_id))
        user = result.scalar_one_or_none()
        if user:
            user.role = role
            await session.commit()


async def get_user_by_tg_id(telegram_id: int) -> Optional[User]:
    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == telegram_id))
        return result.scalar_one_or_none()


# ---------- Drivers ----------

async def get_or_create_driver(user_id: int) -> Driver:
    async with async_session() as session:
        result = await session.execute(select(Driver).where(Driver.user_id == user_id))
        driver = result.scalar_one_or_none()
        if driver is None:
            driver = Driver(user_id=user_id)
            session.add(driver)
            await session.commit()
            await session.refresh(driver)
        return driver


async def update_driver_profile(user_id: int, car_model: str = None, car_plate: str = None) -> None:
    async with async_session() as session:
        result = await session.execute(select(Driver).where(Driver.user_id == user_id))
        driver = result.scalar_one_or_none()
        if driver:
            if car_model is not None:
                driver.car_model = car_model
            if car_plate is not None:
                driver.car_plate = car_plate
            await session.commit()


async def set_driver_online(user_id: int, is_online: bool) -> None:
    async with async_session() as session:
        result = await session.execute(select(Driver).where(Driver.user_id == user_id))
        driver = result.scalar_one_or_none()
        if driver:
            driver.is_online = is_online
            await session.commit()


async def update_driver_location(user_id: int, lat: float, lon: float) -> None:
    async with async_session() as session:
        result = await session.execute(select(Driver).where(Driver.user_id == user_id))
        driver = result.scalar_one_or_none()
        if driver:
            driver.current_lat = lat
            driver.current_lon = lon
            await session.commit()


async def get_available_drivers() -> Sequence[Driver]:
    async with async_session() as session:
        result = await session.execute(
            select(Driver).where(
                Driver.is_online == True,  # noqa: E712
                Driver.is_busy == False,   # noqa: E712
                Driver.current_lat.is_not(None),
            )
        )
        return result.scalars().all()


async def set_driver_busy(driver_id: int, is_busy: bool) -> None:
    async with async_session() as session:
        driver = await session.get(Driver, driver_id)
        if driver:
            driver.is_busy = is_busy
            await session.commit()


async def get_driver_by_id(driver_id: int) -> Optional[Driver]:
    async with async_session() as session:
        return await session.get(Driver, driver_id)


# ---------- Orders ----------

async def create_order(client_id: int, pickup_lat: float, pickup_lon: float) -> Order:
    async with async_session() as session:
        order = Order(client_id=client_id, pickup_lat=pickup_lat, pickup_lon=pickup_lon)
        session.add(order)
        await session.commit()
        await session.refresh(order)
        return order


async def set_order_destination(order_id: int, lat: float = None, lon: float = None,
                                 address: str = None, distance_km: float = None,
                                 price: float = None) -> None:
    async with async_session() as session:
        order = await session.get(Order, order_id)
        if order:
            order.dest_lat = lat
            order.dest_lon = lon
            order.dest_address = address
            order.distance_km = distance_km
            order.price = price
            await session.commit()


async def assign_driver_to_order(order_id: int, driver_id: int) -> bool:
    """Возвращает True, если удалось назначить (заказ ещё не занят)."""
    async with async_session() as session:
        order = await session.get(Order, order_id)
        if order is None or order.status != OrderStatus.SEARCHING:
            return False
        order.driver_id = driver_id
        order.status = OrderStatus.ACCEPTED
        await session.commit()
        return True


async def update_order_status(order_id: int, status: OrderStatus) -> None:
    async with async_session() as session:
        order = await session.get(Order, order_id)
        if order:
            order.status = status
            await session.commit()


async def get_order(order_id: int) -> Optional[Order]:
    async with async_session() as session:
        return await session.get(Order, order_id)


ACTIVE_STATUSES = (OrderStatus.ACCEPTED, OrderStatus.ARRIVED, OrderStatus.IN_PROGRESS)


async def get_active_order_for_driver(driver_id: int) -> Optional[Order]:
    async with async_session() as session:
        result = await session.execute(
            select(Order).where(Order.driver_id == driver_id, Order.status.in_(ACTIVE_STATUSES))
        )
        return result.scalars().first()


async def get_active_order_for_client(client_id: int) -> Optional[Order]:
    async with async_session() as session:
        result = await session.execute(
            select(Order).where(Order.client_id == client_id, Order.status.in_(ACTIVE_STATUSES))
        )
        return result.scalars().first()


# ---------- Live location sharing ----------

async def create_live_share(order_id: int, source_telegram_id: int, source_message_id: int,
                             target_chat_id: int, target_message_id: int) -> None:
    async with async_session() as session:
        share = LiveShare(
            order_id=order_id,
            source_telegram_id=source_telegram_id,
            source_message_id=source_message_id,
            target_chat_id=target_chat_id,
            target_message_id=target_message_id,
        )
        session.add(share)
        await session.commit()


async def get_live_share(source_telegram_id: int, source_message_id: int) -> Optional[LiveShare]:
    async with async_session() as session:
        result = await session.execute(
            select(LiveShare).where(
                LiveShare.source_telegram_id == source_telegram_id,
                LiveShare.source_message_id == source_message_id,
                LiveShare.is_active == True,  # noqa: E712
            )
        )
        return result.scalars().first()


async def deactivate_live_share(share_id: int) -> None:
    async with async_session() as session:
        share = await session.get(LiveShare, share_id)
        if share:
            share.is_active = False
            await session.commit()


async def add_rating(order_id: int, driver_id: int, stars: int, comment: str = None) -> None:
    async with async_session() as session:
        rating = Rating(order_id=order_id, driver_id=driver_id, stars=stars, comment=comment)
        session.add(rating)
        driver = await session.get(Driver, driver_id)
        if driver:
            driver.rating_sum += stars
            driver.rating_count += 1
        await session.commit()
