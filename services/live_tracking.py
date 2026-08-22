from aiogram import Bot
from aiogram.types import Message

from database.db import create_live_share, get_live_share, update_driver_location, deactivate_live_share


async def start_live_share(bot: Bot, message: Message, order_id: int, target_chat_id: int) -> None:
    """Пересылает начало live-геолокации получателю (send_location с live_period)
    и запоминает связку сообщений, чтобы потом обновлять её через edit_message_live_location."""
    sent = await bot.send_location(
        chat_id=target_chat_id,
        latitude=message.location.latitude,
        longitude=message.location.longitude,
        live_period=message.location.live_period,
    )
    await create_live_share(
        order_id=order_id,
        source_telegram_id=message.from_user.id,
        source_message_id=message.message_id,
        target_chat_id=target_chat_id,
        target_message_id=sent.message_id,
    )


async def handle_live_update(bot: Bot, message: Message) -> None:
    """Вызывается на edited_message с location. Находит связку и обновляет карту у получателя."""
    share = await get_live_share(message.from_user.id, message.message_id)
    if not share:
        return
    try:
        await bot.edit_message_live_location(
            chat_id=share.target_chat_id,
            message_id=share.target_message_id,
            latitude=message.location.latitude,
            longitude=message.location.longitude,
        )
    except Exception:
        # получатель мог остановить просмотр, сообщение могло устареть и т.п.
        await deactivate_live_share(share.id)
