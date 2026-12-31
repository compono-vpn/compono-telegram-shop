import re
from pathlib import Path
from typing import Self

from pydantic import Field, SecretStr, field_validator
from pydantic_core.core_schema import FieldValidationInfo

from src.core.constants import API_V1, ASSETS_DIR, BASE_DIR, DOMAIN_REGEX, PAYMENTS_WEBHOOK_PATH
from src.core.enums import Locale, MiniAppAudience, PaymentGatewayType
from src.core.utils.types import LocaleList, StringList

from .base import BaseConfig
from .bot import BotConfig
from .build import BuildConfig
from .experiments import ExperimentsConfig
from .redis import RedisConfig
from .remnawave import RemnawaveConfig
from .validators import validate_not_change_me


class AppConfig(BaseConfig, env_prefix="APP_"):
    domain: SecretStr
    host: str = "0.0.0.0"
    port: int = 5000
    relay_sync_url: str = ""

    locales: LocaleList = LocaleList([Locale.EN])
    default_locale: Locale = Locale.EN

    crypt_key: SecretStr
    assets_dir: Path = ASSETS_DIR
    origins: StringList = StringList("")
    hydra_domains: StringList = StringList("")

    bot: BotConfig = Field(default_factory=BotConfig)
    remnawave: RemnawaveConfig = Field(default_factory=RemnawaveConfig)
    redis: RedisConfig = Field(default_factory=RedisConfig)
    build: BuildConfig = Field(default_factory=BuildConfig)
    experiments: ExperimentsConfig = Field(default_factory=ExperimentsConfig)

    api_url: str = ""
    api_internal_secret: SecretStr = SecretStr("")
    # Direct billing address, used for the reminder endpoints that compono-api does not proxy.
    billing_url: str = ""
    billing_internal_secret: SecretStr = SecretStr("")

    notify_url: str = ""
    notify_token: SecretStr = SecretStr("")

    kafka_brokers: str = "kafka-kafka-bootstrap.kafka.svc.cluster.local:9092"
    kafka_topic_env: str = "stage"
    kafka_group_id: str = "compono-shop"

    @property
    def kafka_notify_topic(self) -> str:
        return f"{self.kafka_topic_env}.compono.notify.user.v1"

    @property
    def kafka_subscription_created_topic(self) -> str:
        return f"{self.kafka_topic_env}.compono-billing.subscription.created.v1"

    @property
    def kafka_subscription_expired_topic(self) -> str:
        return f"{self.kafka_topic_env}.compono-billing.subscription.expired.v1"

    @property
    def kafka_payment_completed_topic(self) -> str:
        return f"{self.kafka_topic_env}.compono-billing.payment.completed.v1"

    @property
    def kafka_payment_canceled_topic(self) -> str:
        return f"{self.kafka_topic_env}.compono-billing.payment.canceled.v1"

    @property
    def kafka_referral_reward_topic(self) -> str:
        return f"{self.kafka_topic_env}.compono-billing.referral.reward.v1"

    # External service base URLs (overridable, non-secret)
    yookassa_api_base: str = "https://api.yookassa.ru"
    yoomoney_api_base: str = "https://yoomoney.ru"
    cryptomus_api_base: str = "https://api.cryptomus.com"
    heleket_api_base: str = "https://api.heleket.com"
    platega_api_base: str = "https://app.platega.io"

    # App URLs (overridable for staging/mirrors)
    trial_return_url: str = "https://componovps.com/trial/success"
    trial_failed_url: str = "https://componovps.com/trial/failed"
    yookassa_receipt_url: str = "https://yookassa.ru/my/i/Z8AkHJ_F9sO_/l"
    portal_url: str = "https://componovpn.org/portal"
    website_url: str = "https://componovpn.com"

    widgets_enabled: bool = False
    mini_app_for: MiniAppAudience = MiniAppAudience.NOBODY
    mini_app_host: str = ""
    mini_app_dir: Path = BASE_DIR / "miniapp" / "dist"
    # «Помощь» opens the bot's help menu (COM-230) instead of the support chat. Off until the owner
    # approves the texts in assets/translations/ru/help.ftl.
    help_menu_enabled: bool = False
    support_desk_enabled: bool = False
    support_desk_url: str = "https://ops.bdtfs.com/compono/support"
    # Ruble gateways (Platega) next to Telegram Stars in the bot checkout; read by
    # src/services/bot_payments.py. Off = Stars only (v0.61.5 behaviour).
    bot_ruble_payments: bool = True

    channel_incentive_enabled: bool = False
    channel_incentive_address: str = ""
    channel_incentive_url: str = ""
    channel_incentive_discount_percent: int = 5
    channel_incentive_prompt_cooldown_seconds: int = 86400

    @property
    def hydra_primary_domain(self) -> str:
        """First domain in HYDRA_DOMAINS list, used as default for fallback URLs."""
        return (
            self.hydra_domains[0]
            if self.hydra_domains and self.hydra_domains[0]
            else "componovpn.com"
        )

    @property
    def hydra_allowed_origins(self) -> set[str]:
        """Set of https:// origins for all hydra domains."""
        return {f"https://{d}" for d in self.hydra_domains if d}

    @property
    def banners_dir(self) -> Path:
        return self.assets_dir / "banners"

    @property
    def translations_dir(self) -> Path:
        return self.assets_dir / "translations"

    def get_webhook(self, gateway_type: PaymentGatewayType) -> str:
        domain = f"https://{self.domain.get_secret_value()}"
        path = f"{API_V1 + PAYMENTS_WEBHOOK_PATH}/{gateway_type.lower()}"
        return domain + path

    @classmethod
    def get(cls) -> Self:
        return cls()

    @field_validator("domain")
    @classmethod
    def validate_domain(cls, field: SecretStr, info: FieldValidationInfo) -> SecretStr:
        validate_not_change_me(field, info)

        if not re.match(DOMAIN_REGEX, field.get_secret_value()):
            raise ValueError("APP_DOMAIN has invalid format")

        return field

    @field_validator("crypt_key")
    @classmethod
    def validate_crypt_key(cls, field: SecretStr, info: FieldValidationInfo) -> SecretStr:
        validate_not_change_me(field, info)

        if not re.match(r"^[A-Za-z0-9+/=]{44}$", field.get_secret_value()):
            raise ValueError("APP_CRYPT_KEY must be a valid 44-character Base64 string")

        return field
