import re

from aiogram import Router
from aiogram.filters import Command as FilterCommand
from aiogram.types import Message
from aiogram_dialog import DialogManager, ShowMode, StartMode
from dishka import FromDishka
from dishka.integrations.aiogram_dialog import inject
from fluentogram import TranslatorRunner
from loguru import logger

from src.bot.keyboards import get_contact_support_keyboard
from src.bot.states import Help
from src.core.config.app import AppConfig
from src.core.enums import Command
from src.core.utils.formatters import affiliate_link
from src.core.utils.formatters import format_user_log as log
from src.core.utils.message_payload import MessagePayload
from src.models.dto import UserDto
from src.services.loyalty_reward import LoyaltyRewardService
from src.services.notification import NotificationService
from src.services.remnawave import RemnawaveService
from src.services.subscription import SubscriptionService
from src.services.user import UserService

router = Router(name=__name__)

REFERRAL_ANNOUNCEMENT = """
<b>🎁 Пригласите друга — получите VPN в подарок</b>

Теперь по вашей пригласительной ссылке:
• друг получает <b>10% скидку</b> на первую оплату;
• вы получаете <b>14 дней VPN</b>, когда друг впервые оплачивает подписку;
• если друг оплачивает 3 месяца или год — вы получаете <b>30 дней VPN</b>.

Откройте бота, нажмите <b>«Пригласить»</b> и отправьте ссылку другу:
https://t.me/compono_bot
""".strip()

LOYALTY_ANNOUNCEMENT = """
<b>Спасибо первым пользователям Compono VPN</b>

Мы добавили активным подписчикам <b>+14 дней VPN</b> и закрепили за ними
<b>30% персональную скидку</b> на будущие оплаты.

Это наш способ сказать спасибо тем, кто был с нами на старте. Проверьте свою
подписку в боте: https://t.me/compono_bot
""".strip()


@inject
@router.message(FilterCommand(Command.PAYSUPPORT.value.command))
async def on_paysupport_command(
    message: Message,
    user: UserDto,
    config: AppConfig,
    i18n: FromDishka[TranslatorRunner],
    notification_service: FromDishka[NotificationService],
) -> None:
    logger.info(f"{log(user)} Call 'paysupport' command")

    text = i18n.get("contact-support-paysupport")
    support_username = config.bot.support_username.get_secret_value()

    await notification_service.notify_user(
        user=user,
        payload=MessagePayload.not_deleted(
            i18n_key="ntf-command-paysupport",
            reply_markup=get_contact_support_keyboard(support_username, text),
        ),
    )


@inject
@router.message(FilterCommand(Command.HELP.value.command))
async def on_help_command(
    message: Message,
    user: UserDto,
    dialog_manager: DialogManager,
    config: AppConfig,
    i18n: FromDishka[TranslatorRunner],
    notification_service: FromDishka[NotificationService],
) -> None:
    logger.info(f"{log(user)} Call 'help' command")

    if config.help_menu_enabled:
        await dialog_manager.start(
            state=Help.MAIN,
            mode=StartMode.RESET_STACK,
            show_mode=ShowMode.DELETE_AND_SEND,
        )
        return

    text = i18n.get("contact-support-help")
    support_username = config.bot.support_username.get_secret_value()

    await notification_service.notify_user(
        user=user,
        payload=MessagePayload.not_deleted(
            i18n_key="ntf-command-help",
            reply_markup=get_contact_support_keyboard(support_username, text),
        ),
    )


# /delete is an emergency tool for removing problematic users.
# Kept until the Django admin panel covers user deletion.
@inject
@router.message(FilterCommand("delete"))
async def on_delete_command(
    message: Message,
    user: UserDto,
    user_service: FromDishka[UserService],
    subscription_service: FromDishka[SubscriptionService],
    remnawave_service: FromDishka[RemnawaveService],
) -> None:
    if not user.is_privileged:
        return

    args = message.text.split(maxsplit=1) if message.text else []
    if len(args) < 2 or not args[1].strip().lstrip("-").isdigit():
        await message.answer("Usage: /delete <telegram_id>")
        return

    target_telegram_id = int(args[1].strip())

    if target_telegram_id == user.telegram_id:
        await message.answer("Cannot delete yourself")
        return

    target_user = await user_service.get(telegram_id=target_telegram_id)
    if not target_user:
        await message.answer(f"User {target_telegram_id} not found")
        return

    # Delete from Remnawave (VPN panel)
    try:
        await remnawave_service.delete_user(target_user)
    except Exception as e:
        logger.warning(f"{log(user)} Failed to delete user from panel: {e}")

    # Clear subscription caches before cascade delete
    subscription = await subscription_service.get_current(target_telegram_id)
    if subscription and subscription.id:
        await subscription_service.clear_subscription_cache(subscription.id, target_telegram_id)

    # Delete from bot DB (subscriptions cascade-delete via FK)
    await user_service.delete(target_user)

    await message.answer(f"Deleted user {target_telegram_id} ({target_user.name})")
    logger.info(f"{log(user)} Deleted user '{target_telegram_id}' via /delete command")


@router.message(FilterCommand("afflink"))
async def on_afflink_command(
    message: Message,
    user: UserDto,
) -> None:
    if not user.is_privileged:
        return

    args = message.text.split(maxsplit=1) if message.text else []
    affiliate_id = re.sub(r"[^A-Za-z0-9_]", "", args[1].strip()) if len(args) > 1 else ""
    if not affiliate_id:
        await message.answer("Usage: /afflink <affiliate_id> (letters, digits, _)")
        return

    if message.bot is None:
        return

    me = await message.bot.get_me()
    link = affiliate_link(me.username or "compono_bot", affiliate_id)

    await message.answer(
        f"Affiliate link for <code>aff-{affiliate_id}</code>:\n{link}\n\n"
        f"Paid conversions land under source <code>aff-{affiliate_id}</code> "
        f"in the funnel report (compono-billing analytics/funnel.sql)."
    )
    logger.info(f"{log(user)} Minted affiliate link for '{affiliate_id}'")


@router.message(FilterCommand("announce_referral"))
async def on_announce_referral_command(
    message: Message,
    user: UserDto,
) -> None:
    if not user.is_privileged:
        return

    args = message.text.split(maxsplit=1) if message.text else []
    channel = args[1].strip() if len(args) > 1 and args[1].strip() else "@compono_channel"

    if message.bot is None:
        return

    await message.bot.send_message(
        chat_id=channel,
        text=REFERRAL_ANNOUNCEMENT,
        disable_web_page_preview=True,
    )
    await message.answer(f"Referral announcement sent to {channel}")
    logger.info(f"{log(user)} Sent referral announcement to '{channel}'")


@inject
@router.message(FilterCommand("grant_loyalty_reward"))
async def on_grant_loyalty_reward_command(
    message: Message,
    user: UserDto,
    loyalty_reward_service: FromDishka[LoyaltyRewardService],
) -> None:
    if not user.is_privileged:
        return

    args = set((message.text or "").split()[1:])
    include_trials = "include-trials" in args
    confirmed = "confirm" in args

    if confirmed:
        result = await loyalty_reward_service.grant(include_trials=include_trials)
    else:
        result = await loyalty_reward_service.preview(include_trials=include_trials)

    await message.answer(result.to_admin_message(dry_run=not confirmed))
    logger.info(
        f"{log(user)} Ran loyalty reward command confirmed={confirmed} "
        f"include_trials={include_trials}"
    )


@router.message(FilterCommand("announce_loyalty"))
async def on_announce_loyalty_command(
    message: Message,
    user: UserDto,
) -> None:
    if not user.is_privileged:
        return

    args = message.text.split(maxsplit=1) if message.text else []
    channel = args[1].strip() if len(args) > 1 and args[1].strip() else "@compono_channel"

    if message.bot is None:
        return

    await message.bot.send_message(
        chat_id=channel,
        text=LOYALTY_ANNOUNCEMENT,
        disable_web_page_preview=True,
    )
    await message.answer(f"Loyalty announcement sent to {channel}")
    logger.info(f"{log(user)} Sent loyalty announcement to '{channel}'")
