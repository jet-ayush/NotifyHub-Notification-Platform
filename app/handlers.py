import asyncio

from app.schemas import NotificationRead


async def send_notification(notification: NotificationRead) -> None:
    if notification.channel == "email":
        await send_email(notification)
    elif notification.channel == "sms":
        await send_sms(notification)
    elif notification.channel == "webhook":
        await send_webhook(notification)
    elif notification.channel == "in_app":
        await send_in_app(notification)


async def send_email(notification: NotificationRead) -> None:
    await asyncio.sleep(0.1)
    print(f"email sent to {notification.recipient}: {notification.subject}")


async def send_sms(notification: NotificationRead) -> None:
    await asyncio.sleep(0.1)
    print(f"sms sent to {notification.recipient}")


async def send_webhook(notification: NotificationRead) -> None:
    await asyncio.sleep(0.1)
    print(f"webhook delivered to {notification.recipient}")


async def send_in_app(notification: NotificationRead) -> None:
    await asyncio.sleep(0.1)
    print(f"in-app notification stored for {notification.recipient}")
