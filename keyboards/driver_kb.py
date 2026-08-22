from aiogram.types import (
    ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton,
)


def driver_main_menu_kb(is_online: bool) -> ReplyKeyboardMarkup:
    toggle_text = "🔴 Уйти с линии" if is_online else "🟢 Выйти на линию"
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=toggle_text)],
                  [KeyboardButton(text="💰 Моя статистика")]],
        resize_keyboard=True,
    )


def share_location_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📍 Поделиться геолокацией", request_location=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def order_response_kb(order_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Принять", callback_data=f"driver_accept_{order_id}"),
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"driver_decline_{order_id}"),
        ]
    ])


def trip_progress_kb(order_id: int, stage: str) -> InlineKeyboardMarkup:
    """stage: 'accepted' -> показать 'Я на месте'; 'arrived' -> 'Начать поездку'; 'in_progress' -> 'Завершить поездку'"""
    buttons = {
        "accepted": [[InlineKeyboardButton(text="📍 Я на месте", callback_data=f"trip_arrived_{order_id}")]],
        "arrived": [[InlineKeyboardButton(text="▶️ Начать поездку", callback_data=f"trip_start_{order_id}")]],
        "in_progress": [[InlineKeyboardButton(text="🏁 Завершить поездку", callback_data=f"trip_finish_{order_id}")]],
    }
    return InlineKeyboardMarkup(inline_keyboard=buttons.get(stage, []))
