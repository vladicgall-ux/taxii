from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from database.db import get_or_create_user, set_user_role, get_or_create_driver
from database.models import Role
from keyboards.client_kb import role_choice_kb, client_main_menu_kb
from keyboards.driver_kb import driver_main_menu_kb
from states.states import DriverRegistration

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message):
    user = await get_or_create_user(message.from_user.id, message.from_user.full_name)

    if user.role == Role.CLIENT:
        await message.answer(
            f"С возвращением, {message.from_user.first_name}! 🚕",
            reply_markup=client_main_menu_kb(),
        )
        return
    elif user.role == Role.DRIVER:
        driver = await get_or_create_driver(user.id)
        await message.answer(
            f"С возвращением, {message.from_user.first_name}! 🚗",
            reply_markup=driver_main_menu_kb(driver.is_online),
        )
        return

    await message.answer(
        "Добро пожаловать в Такси-бот! 👋\n\nВыберите, кто вы:",
        reply_markup=role_choice_kb(),
    )


@router.callback_query(F.data == "role_client")
async def choose_role_client(callback: CallbackQuery):
    await set_user_role(callback.from_user.id, Role.CLIENT)
    await callback.message.edit_text("Вы зарегистрированы как клиент ✅")
    await callback.message.answer(
        "Нажмите «Заказать такси», чтобы вызвать машину.",
        reply_markup=client_main_menu_kb(),
    )
    await callback.answer()


@router.callback_query(F.data == "role_driver")
async def choose_role_driver(callback: CallbackQuery, state: FSMContext):
    await set_user_role(callback.from_user.id, Role.DRIVER)
    await callback.message.edit_text("Вы зарегистрированы как водитель ✅\n\nДавайте заполним профиль.")
    await callback.message.answer("Укажите модель вашего автомобиля (например: Kia Rio, белый):")
    await state.set_state(DriverRegistration.waiting_car_model)
    await callback.answer()
