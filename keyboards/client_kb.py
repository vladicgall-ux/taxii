from aiogram.types import (
    ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardRemove,
)


def role_choice_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🧍 Я клиент", callback_data="role_client")],
        [InlineKeyboardButton(text="🚗 Я водитель", callback_data="role_driver")],
    ])


def client_main_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="🚕 Заказать такси")],
                  [KeyboardButton(text="📜 Мои поездки")]],
        resize_keyboard=True,
    )


def request_location_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📍 Отправить геолокацию", request_location=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def destination_choice_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📍 Отправить точку на карте", request_location=True)],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def confirm_order_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить заказ", callback_data="order_confirm")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="order_cancel")],
    ])


def cancel_search_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Отменить поиск", callback_data="search_cancel")],
    ])


def rating_kb(order_id: int) -> InlineKeyboardMarkup:
    row = [InlineKeyboardButton(text="⭐" * i, callback_data=f"rate_{order_id}_{i}") for i in range(1, 6)]
    return InlineKeyboardMarkup(inline_keyboard=[row])


def remove_kb() -> ReplyKeyboardRemove:
    return ReplyKeyboardRemove()
