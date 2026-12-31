from typing import Final

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram_dialog import StartMode
from aiogram_dialog.widgets.kbd import Row, Start, Url, WebApp
from aiogram_dialog.widgets.text import Format
from magic_filter import F

from src.bot.states import DashboardUser, MainMenu, Subscription
from src.bot.widgets.i18n_format import I18nFormat
from src.core.config import AppConfig
from src.core.constants import (
    CANCEL_SURVEY_PREFIX,
    DEDICATED_IP_PREFIX,
    GOTO_PREFIX,
    OUTAGE_NOTICE_PREFIX,
    PAYMENT_NUDGE_PREFIX,
    PURCHASE_PERIODS,
    PURCHASE_PLANS,
    PURCHASE_PREFIX,
    RECOVERY_OFFER_PREFIX,
    REPOSITORY,
    SETUP_CHECKIN_PREFIX,
    SOURCE_SURVEY_PREFIX,
    SUPPORT_PREFIX,
    T_ME,
)
from src.core.enums import (
    CancelSurveyReason,
    DedicatedIpCountry,
    PurchaseType,
    SetupCheckinAnswer,
    SourceSurveyAnswer,
    SupportTopic,
)
from src.core.utils.formatters import format_username_to_url
from src.services.bot_payments import RUBLE_SUPPORT_URL

CALLBACK_CHANNEL_CONFIRM: Final[str] = "channel_confirm"
CALLBACK_RULES_ACCEPT: Final[str] = "rules_accept"

connect_buttons = (
    WebApp(
        text=I18nFormat("btn-menu-connect"),
        url=Format("{url}"),
        id="connect_miniapp",
        when=F["is_app"] & F["connectable"],
    ),
    Url(
        text=I18nFormat("btn-menu-connect"),
        url=Format("{url}"),
        id="connect_sub_page",
        when=~F["is_app"] & F["connectable"],
    ),
)

back_main_menu_button = (
    Row(
        Start(
            text=I18nFormat("btn-back-main-menu"),
            id="back_main_menu",
            state=MainMenu.MAIN,
            mode=StartMode.RESET_STACK,
        ),
    ),
)

main_menu_button = (
    Start(
        text=I18nFormat("btn-main-menu"),
        id="back_main_menu",
        state=MainMenu.MAIN,
        mode=StartMode.RESET_STACK,
    ),
)


def get_goto_buttons(is_referral_enable: bool) -> list[InlineKeyboardButton]:
    buttons = [
        InlineKeyboardButton(
            text="btn-contact-support",
        ),
        InlineKeyboardButton(
            text="btn-goto-subscription",
            callback_data=f"{GOTO_PREFIX}{Subscription.MAIN.state}",
        ),
        InlineKeyboardButton(
            text="btn-goto-promocode",
            callback_data=f"{GOTO_PREFIX}{Subscription.PROMOCODE.state}",
        ),
    ]

    if is_referral_enable:
        buttons.append(
            InlineKeyboardButton(
                text="btn-goto-invite",
                callback_data=f"{GOTO_PREFIX}{MainMenu.INVITE.state}",
            )
        )

    return buttons


def get_renew_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text="btn-goto-subscription-renew",
            callback_data=f"{GOTO_PREFIX}{PURCHASE_PREFIX}{PurchaseType.RENEW}",
        ),
    )
    return builder.as_markup()


def get_price_notice_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text="btn-price-notice-renew",
            callback_data=f"{GOTO_PREFIX}{PURCHASE_PREFIX}{PURCHASE_PERIODS}",
        ),
    )
    return builder.as_markup()


def get_server_notice_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text="btn-server-notice-plans",
            callback_data=f"{GOTO_PREFIX}{PURCHASE_PREFIX}{PURCHASE_PLANS}",
        ),
    )
    return builder.as_markup()


def get_buy_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text="btn-goto-subscription",
            callback_data=f"{GOTO_PREFIX}{PURCHASE_PREFIX}{PurchaseType.NEW}",
        ),
    )
    return builder.as_markup()


def get_channel_keyboard(channel_link: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text="btn-channel-join",
            url=channel_link,
        ),
    )
    builder.row(
        InlineKeyboardButton(
            text="btn-channel-confirm",
            callback_data=CALLBACK_CHANNEL_CONFIRM,
        ),
    )
    return builder.as_markup()


def get_rules_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text="btn-rules-accept",
            callback_data=CALLBACK_RULES_ACCEPT,
        ),
    )
    return builder.as_markup()


def support_callback(topic: SupportTopic) -> str:
    return f"{SUPPORT_PREFIX}{topic}"


def support_button(
    config: AppConfig, topic: SupportTopic, text: str, *, label: str = "btn-contact-support"
) -> InlineKeyboardButton:
    if config.support_desk_enabled:
        return InlineKeyboardButton(text=label, callback_data=support_callback(topic))
    username = config.bot.support_username.get_secret_value()
    return InlineKeyboardButton(text=label, url=format_username_to_url(username, text))


def get_contact_support_keyboard(
    config: AppConfig, topic: SupportTopic, text: str
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(support_button(config, topic, text))
    return builder.as_markup()


def get_remnashop_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(
            text="btn-remnashop-github",
            url=REPOSITORY,
        ),
        InlineKeyboardButton(
            text="btn-remnashop-telegram",
            url=f"{T_ME}remna_shop",
        ),
    )

    return builder.as_markup()


def get_connect_keyboard(connect_url: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text="btn-notification-connect",
            url=connect_url,
        ),
    )
    return builder.as_markup()


def get_user_keyboard(telegram_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(
            text="btn-goto-user-profile",
            callback_data=f"{GOTO_PREFIX}{DashboardUser.MAIN.state}:{telegram_id}",
        ),
    )

    return builder.as_markup()


def get_cancel_survey_keyboard(payment_id: str) -> InlineKeyboardMarkup:
    def _button(text: str, reason: CancelSurveyReason) -> InlineKeyboardButton:
        return InlineKeyboardButton(
            text=text,
            callback_data=f"{CANCEL_SURVEY_PREFIX}{payment_id}:{reason.value}",
        )

    builder = InlineKeyboardBuilder()
    builder.row(
        _button("btn-cancel-survey-too-expensive", CancelSurveyReason.TOO_EXPENSIVE),
        _button("btn-cancel-survey-card-failed", CancelSurveyReason.CARD_FAILED),
    )
    builder.row(
        _button("btn-cancel-survey-page-froze", CancelSurveyReason.PAGE_FROZE),
        _button("btn-cancel-survey-got-distracted", CancelSurveyReason.GOT_DISTRACTED),
    )
    builder.row(
        _button("btn-cancel-survey-will-think", CancelSurveyReason.WILL_THINK),
        _button("btn-cancel-survey-other", CancelSurveyReason.OTHER),
    )
    return builder.as_markup()


def get_payment_nudge_keyboard(
    payment_url: str, payment_id: str | None = None, stars: bool = True
) -> InlineKeyboardMarkup:
    # «Другой способ» (payment_id given) reopens the method list for the same plan and period
    # (routers/extra/payment_nudge.py); it is left out while the bot sells for Stars only.
    builder = InlineKeyboardBuilder()
    pay = InlineKeyboardButton(
        text="btn-payment-nudge-pay" if stars else "btn-payment-nudge-pay-rub", url=payment_url
    )
    if payment_id is None:
        builder.row(pay)
    else:
        builder.row(
            pay,
            InlineKeyboardButton(
                text="btn-payment-nudge-other",
                callback_data=f"{PAYMENT_NUDGE_PREFIX}{payment_id}",
            ),
        )
    return builder.as_markup()


def get_crypto_payment_keyboard(
    outcome: str, payment_url: str, *, desk: bool = False
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if outcome == "underpaid" and payment_url:
        builder.row(InlineKeyboardButton(text="btn-crypto-pay-rest", url=payment_url))
    if outcome == "expired":
        builder.row(
            InlineKeyboardButton(
                text="btn-goto-subscription",
                callback_data=f"{GOTO_PREFIX}{Subscription.MAIN.state}",
            )
        )
    target = (
        {"callback_data": support_callback(SupportTopic.PAY)}
        if desk
        else {"url": RUBLE_SUPPORT_URL}
    )
    builder.row(InlineKeyboardButton(text="btn-ruble-support", **target))
    return builder.as_markup()


def get_outage_notice_keyboard(kind: str, incident_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        *(
            InlineKeyboardButton(
                text=f"btn-outage-{decision}",
                callback_data=f"{OUTAGE_NOTICE_PREFIX}{decision}:{kind}:{incident_id}",
            )
            for decision in ("send", "skip")
        )
    )
    return builder.as_markup()


def get_recovery_offer_keyboard(payment_id: str | None) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text="btn-recovery-offer-accept",
            callback_data=f"{RECOVERY_OFFER_PREFIX}{payment_id or '-'}",
        )
    )
    return builder.as_markup()


def get_source_survey_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for answer in SourceSurveyAnswer:
        builder.row(
            InlineKeyboardButton(
                text=f"btn-source-survey-{answer.value.lower().replace('_', '-')}",
                callback_data=f"{SOURCE_SURVEY_PREFIX}{answer.value}",
            )
        )
    return builder.as_markup()


OFFERED_DEDICATED_IP_COUNTRIES = (DedicatedIpCountry.SE, DedicatedIpCountry.NL)


def get_dedicated_ip_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for country in OFFERED_DEDICATED_IP_COUNTRIES:
        builder.row(
            InlineKeyboardButton(
                text=f"btn-dedicated-ip-{country.value.lower()}",
                callback_data=f"{DEDICATED_IP_PREFIX}{country.value}",
            )
        )
    return builder.as_markup()


def get_setup_reminder_keyboard(
    connect_url: str, support: InlineKeyboardButton
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="btn-notification-connect", url=connect_url))
    builder.row(support)
    return builder.as_markup()


def get_setup_checkin_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text="btn-setup-checkin-yes",
            callback_data=f"{SETUP_CHECKIN_PREFIX}{SetupCheckinAnswer.CONNECTED.value}",
        ),
        InlineKeyboardButton(
            text="btn-setup-checkin-no",
            callback_data=f"{SETUP_CHECKIN_PREFIX}{SetupCheckinAnswer.NOT_CONNECTED.value}",
        ),
    )
    return builder.as_markup()
