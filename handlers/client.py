from aiogram import Router, F, Bot
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from database.db import (
    get_user_by_tg_id, create_order, set_order_destination, get_order,
    update_order_status, get_driver_by_id, add_rating, get_active_order_for_client,
)
from services.live_tracking import start_live_share, handle_live_update
from database.models import Role, OrderStatus
from keyboards.client_kb import (
    client_main_menu_kb, request_location_kb, destination_choice_kb,
    confirm_order_kb, cancel_search_kb, rating_kb, remove_kb,
)
from keyboards.driver_kb import order_response_kb
from services.pricing import calc_distance_km, calc_price
from services.matching import find_nearest_drivers
from states.states import ClientOrder

router = Router()


def _client_only(message: Message):
    """Простая проверка роли будет через FSM/БД внутри хендлеров ниже."""
    pass


@router.message(F.text == "🚕 Заказать такси")
async def start_order(message: Message, state: FSMContext):
    user = await get_user_by_tg_id(message.from_user.id)
    if not user or user.role != Role.CLIENT:
        return  # не клиент — игнорируем (роутер для водителей обработает своё)

    await state.set_state(ClientOrder.waiting_pickup)
    await message.answer(
        "Отправьте вашу текущую геолокацию, чтобы мы знали, откуда забрать 📍",
        reply_markup=request_location_kb(),
    )


@router.message(ClientOrder.waiting_pickup, F.location)
async def pickup_received(message: Message, state: FSMContext):
    user = await get_user_by_tg_id(message.from_user.id)
    order = await create_order(user.id, message.location.latitude, message.location.longitude)

    await state.update_data(order_id=order.id)
    await state.set_state(ClientOrder.waiting_destination)

    await message.answer(
        "Точка отправления принята ✅\n\nТеперь отправьте точку назначения на карте "
        "(в Telegram: скрепка → Локация → выберите точку на карте и отправьте).",
        reply_markup=destination_choice_kb(),
    )


@router.message(ClientOrder.waiting_destination, F.location)
async def destination_received(message: Message, state: FSMContext):
    data = await state.get_data()
    order = await get_order(data["order_id"])

    distance = calc_distance_km(
        order.pickup_lat, order.pickup_lon,
        message.location.latitude, message.location.longitude,
    )
    price = calc_price(distance)

    await set_order_destination(
        order.id,
        lat=message.location.latitude,
        lon=message.location.longitude,
        distance_km=distance,
        price=price,
    )

    await state.set_state(ClientOrder.confirming)
    await message.answer(
        f"📍 Расстояние: {distance} км\n"
        f"💰 Примерная стоимость: {int(price)} ₽\n\n"
        f"Подтвердить заказ?",
        reply_markup=confirm_order_kb(),
    )


@router.callback_query(ClientOrder.confirming, F.data == "order_confirm")
async def confirm_order(callback: CallbackQuery, state: FSMContext, bot: Bot):
    data = await state.get_data()
    order = await get_order(data["order_id"])

    await callback.message.edit_text("🔎 Ищем ближайшего свободного водителя...")
    await state.set_state(ClientOrder.searching)

    drivers = await find_nearest_drivers(order.pickup_lat, order.pickup_lon)

    if not drivers:
        await callback.message.answer(
            "😔 Сейчас нет свободных водителей поблизости. Попробуйте позже.",
            reply_markup=client_main_menu_kb(),
        )
        await update_order_status(order.id, OrderStatus.CANCELLED)
        await state.clear()
        await callback.answer()
        return

    # Рассылаем заявку ближайшим водителям
    for driver in drivers:
        try:
            await bot.send_message(
                driver.user.telegram_id if driver.user else None,
                f"🚕 Новый заказ!\n\n"
                f"Расстояние до клиента: уточняется на месте\n"
                f"Поездка: {order.distance_km} км\n"
                f"Стоимость: {int(order.price)} ₽",
                reply_markup=order_response_kb(order.id),
            )
        except Exception:
            continue

    await callback.message.answer(
        "Заявка отправлена водителям. Ожидайте подтверждения ⏳",
        reply_markup=cancel_search_kb(),
    )
    await callback.answer()


@router.callback_query(F.data == "order_cancel")
async def cancel_order_before_confirm(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    if data.get("order_id"):
        await update_order_status(data["order_id"], OrderStatus.CANCELLED)
    await state.clear()
    await callback.message.edit_text("Заказ отменён.")
    await callback.message.answer("Главное меню:", reply_markup=client_main_menu_kb())
    await callback.answer()


@router.callback_query(F.data == "search_cancel")
async def cancel_search(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    order_id = data.get("order_id")
    if order_id:
        order = await get_order(order_id)
        if order and order.status == OrderStatus.SEARCHING:
            await update_order_status(order_id, OrderStatus.CANCELLED)
            await callback.message.edit_text("Поиск отменён.")
        else:
            await callback.message.edit_text("Водитель уже найден, отменить поиск нельзя. Используйте отмену поездки.")
    await state.clear()
    await callback.message.answer("Главное меню:", reply_markup=client_main_menu_kb())
    await callback.answer()


@router.message(F.location.live_period)
async def client_live_location_start(message: Message):
    """Клиент включил трансляцию геопозиции — пересылаем водителю, если есть активный заказ."""
    user = await get_user_by_tg_id(message.from_user.id)
    if not user or user.role != Role.CLIENT:
        return

    order = await get_active_order_for_client(user.id)
    if not order or not order.driver_id:
        return

    driver = await get_driver_by_id(order.driver_id)
    if not driver:
        return

    from database.db import async_session
    from database.models import User as UserModel
    from sqlalchemy import select
    async with async_session() as session:
        result = await session.execute(select(UserModel).where(UserModel.id == driver.user_id))
        driver_user = result.scalar_one_or_none()
    if not driver_user:
        return

    bot: Bot = message.bot
    await start_live_share(bot, message, order.id, driver_user.telegram_id)
    await message.answer("📡 Водитель видит вашу трансляцию геопозиции на карте.")


@router.edited_message(F.location)
async def client_live_location_update(message: Message):
    user = await get_user_by_tg_id(message.from_user.id)
    if not user or user.role != Role.CLIENT:
        return
    bot: Bot = message.bot
    await handle_live_update(bot, message)


@router.callback_query(F.data.startswith("rate_"))
async def rate_driver(callback: CallbackQuery, state: FSMContext):
    _, order_id, stars = callback.data.split("_")
    order = await get_order(int(order_id))
    if order and order.driver_id:
        await add_rating(order.id, order.driver_id, int(stars))
    await callback.message.edit_text(f"Спасибо за оценку! {'⭐' * int(stars)}")
    await state.clear()
    await callback.answer()
