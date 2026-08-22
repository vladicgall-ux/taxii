from aiogram import Router, F, Bot
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from database.db import (
    get_user_by_tg_id, get_or_create_driver, update_driver_profile, set_driver_online,
    update_driver_location, assign_driver_to_order, get_order, set_driver_busy,
    update_order_status, get_driver_by_id, get_active_order_for_driver,
)
from database.models import Role, OrderStatus
from keyboards.driver_kb import (
    driver_main_menu_kb, share_location_kb, trip_progress_kb,
)
from keyboards.client_kb import rating_kb, client_main_menu_kb
from states.states import DriverRegistration, DriverTrip
from services.live_tracking import start_live_share, handle_live_update

router = Router()


# ---------- Регистрация ----------

@router.message(DriverRegistration.waiting_car_model)
async def get_car_model(message: Message, state: FSMContext):
    await state.update_data(car_model=message.text)
    await state.set_state(DriverRegistration.waiting_car_plate)
    await message.answer("Теперь укажите гос. номер автомобиля:")


@router.message(DriverRegistration.waiting_car_plate)
async def get_car_plate(message: Message, state: FSMContext):
    data = await state.get_data()
    user = await get_user_by_tg_id(message.from_user.id)
    await get_or_create_driver(user.id)
    await update_driver_profile(user.id, car_model=data["car_model"], car_plate=message.text)

    driver = await get_or_create_driver(user.id)
    await state.clear()
    await message.answer(
        "Профиль заполнен ✅ Теперь вы можете выходить на линию.",
        reply_markup=driver_main_menu_kb(driver.is_online),
    )


# ---------- Статус онлайн/оффлайн ----------

@router.message(F.text.in_(["🟢 Выйти на линию", "🔴 Уйти с линии"]))
async def toggle_online(message: Message, state: FSMContext):
    user = await get_user_by_tg_id(message.from_user.id)
    if not user or user.role != Role.DRIVER:
        return

    driver = await get_or_create_driver(user.id)
    new_status = not driver.is_online

    if new_status:
        # Просим геолокацию перед выходом на линию
        await state.set_state(DriverTrip.waiting_live_location)
        await message.answer(
            "Отправьте вашу текущую геолокацию, чтобы начать получать заказы 📍",
            reply_markup=share_location_kb(),
        )
    else:
        await set_driver_online(user.id, False)
        await message.answer("Вы ушли с линии.", reply_markup=driver_main_menu_kb(False))


@router.message(DriverTrip.waiting_live_location, F.location)
async def driver_location_received(message: Message, state: FSMContext):
    user = await get_user_by_tg_id(message.from_user.id)
    await update_driver_location(user.id, message.location.latitude, message.location.longitude)
    await set_driver_online(user.id, True)
    await state.clear()
    await message.answer(
        "Вы на линии 🟢 Ожидайте заказы.\n\n"
        "Совет: включите трансляцию live-геолокации в Telegram (скрепка → Локация → Транслировать геопозицию), "
        "чтобы клиент видел, где вы едете.",
        reply_markup=driver_main_menu_kb(True),
    )


# ---------- Приём заказа ----------

@router.callback_query(F.data.startswith("driver_accept_"))
async def driver_accept_order(callback: CallbackQuery, bot: Bot):
    order_id = int(callback.data.split("_")[-1])
    user = await get_user_by_tg_id(callback.from_user.id)
    driver = await get_or_create_driver(user.id)

    success = await assign_driver_to_order(order_id, driver.id)

    if not success:
        await callback.message.edit_text("😔 Этот заказ уже принял другой водитель.")
        await callback.answer()
        return

    await set_driver_busy(driver.id, True)
    order = await get_order(order_id)

    await callback.message.edit_text(
        f"✅ Вы приняли заказ #{order.id}\n"
        f"Поездка: {order.distance_km} км, {int(order.price)} ₽\n\n"
        f"Едьте к точке подачи (координаты: {order.pickup_lat:.5f}, {order.pickup_lon:.5f})",
        reply_markup=trip_progress_kb(order.id, "accepted"),
    )

    # Уведомляем клиента
    client_user = await get_user_by_tg_id_by_internal(order.client_id)
    if client_user:
        await bot.send_message(
            client_user.telegram_id,
            f"🚗 Водитель найден!\n"
            f"Машина: {driver.car_model or '—'}\n"
            f"Номер: {driver.car_plate or '—'}\n"
            f"Рейтинг: {driver.rating} ⭐\n\n"
            f"Водитель уже едет к вам.",
        )
    await callback.answer("Заказ принят!")


@router.callback_query(F.data.startswith("driver_decline_"))
async def driver_decline_order(callback: CallbackQuery):
    await callback.message.edit_text("Вы отклонили заказ.")
    await callback.answer()


# ---------- Ход поездки ----------

@router.callback_query(F.data.startswith("trip_arrived_"))
async def trip_arrived(callback: CallbackQuery, bot: Bot):
    order_id = int(callback.data.split("_")[-1])
    order = await get_order(order_id)
    await update_order_status(order_id, OrderStatus.ARRIVED)

    await callback.message.edit_text(
        f"📍 Отмечено: вы на месте подачи (заказ #{order_id})",
        reply_markup=trip_progress_kb(order_id, "arrived"),
    )

    client_user = await get_user_by_tg_id_by_internal(order.client_id)
    if client_user:
        await bot.send_message(client_user.telegram_id, "🚗 Водитель приехал и ожидает вас!")
    await callback.answer()


@router.callback_query(F.data.startswith("trip_start_"))
async def trip_start(callback: CallbackQuery, bot: Bot):
    order_id = int(callback.data.split("_")[-1])
    order = await get_order(order_id)
    await update_order_status(order_id, OrderStatus.IN_PROGRESS)

    await callback.message.edit_text(
        f"▶️ Поездка началась (заказ #{order_id})",
        reply_markup=trip_progress_kb(order_id, "in_progress"),
    )

    client_user = await get_user_by_tg_id_by_internal(order.client_id)
    if client_user:
        await bot.send_message(client_user.telegram_id, "▶️ Поездка началась. Хорошей дороги!")
    await callback.answer()


@router.callback_query(F.data.startswith("trip_finish_"))
async def trip_finish(callback: CallbackQuery, bot: Bot):
    order_id = int(callback.data.split("_")[-1])
    order = await get_order(order_id)
    await update_order_status(order_id, OrderStatus.COMPLETED)

    driver = await get_driver_by_id(order.driver_id)
    if driver:
        await set_driver_busy(driver.id, False)

    await callback.message.edit_text(
        f"🏁 Поездка завершена (заказ #{order_id})\nСтоимость: {int(order.price)} ₽",
        reply_markup=None,
    )

    client_user = await get_user_by_tg_id_by_internal(order.client_id)
    if client_user:
        await bot.send_message(
            client_user.telegram_id,
            f"🏁 Поездка завершена! Стоимость: {int(order.price)} ₽\n\nОцените поездку:",
            reply_markup=rating_kb(order.id),
        )
    await callback.answer()


@router.message(F.location.live_period)
async def driver_live_location_start(message: Message):
    """Срабатывает, когда водитель нажал «Транслировать геопозицию» (не одноразовая точка)."""
    user = await get_user_by_tg_id(message.from_user.id)
    if not user or user.role != Role.DRIVER:
        return

    driver = await get_or_create_driver(user.id)
    await update_driver_location(user.id, message.location.latitude, message.location.longitude)

    order = await get_active_order_for_driver(driver.id)
    if not order:
        return  # нет активной поездки — просто обновили координаты, транслировать некому

    client_user = await get_user_by_tg_id_by_internal(order.client_id)
    if not client_user:
        return

    from aiogram import Bot
    bot: Bot = message.bot
    await start_live_share(bot, message, order.id, client_user.telegram_id)
    await message.answer("📡 Трансляция геопозиции запущена — клиент видит вас на карте в реальном времени.")


@router.edited_message(F.location)
async def driver_live_location_update(message: Message):
    """Срабатывает на каждое автоматическое обновление live-геопозиции водителя."""
    user = await get_user_by_tg_id(message.from_user.id)
    if not user or user.role != Role.DRIVER:
        return

    await update_driver_location(user.id, message.location.latitude, message.location.longitude)

    from aiogram import Bot
    bot: Bot = message.bot
    await handle_live_update(bot, message)


@router.message(F.text == "💰 Моя статистика")
async def driver_stats(message: Message):
    user = await get_user_by_tg_id(message.from_user.id)
    if not user or user.role != Role.DRIVER:
        return
    driver = await get_or_create_driver(user.id)
    await message.answer(
        f"🚗 Ваша статистика:\n"
        f"Рейтинг: {driver.rating} ⭐ ({driver.rating_count} оценок)\n"
        f"Статус: {'на линии 🟢' if driver.is_online else 'не на линии 🔴'}"
    )


# ---------- Вспомогательное ----------

async def get_user_by_tg_id_by_internal(internal_user_id: int):
    """Найти пользователя по внутреннему ID (User.id), а не telegram_id."""
    from database.db import async_session
    from database.models import User
    from sqlalchemy import select

    async with async_session() as session:
        result = await session.execute(select(User).where(User.id == internal_user_id))
        return result.scalar_one_or_none()
