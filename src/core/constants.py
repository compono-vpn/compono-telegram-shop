import re
from datetime import timezone
from pathlib import Path
from re import Pattern
from typing import Final

BASE_DIR: Final[Path] = Path(__file__).resolve().parents[2]
ASSETS_DIR: Final[Path] = BASE_DIR / "assets"
LOG_DIR: Final[Path] = BASE_DIR / "logs"

DOMAIN_REGEX: Pattern[str] = re.compile(r"^(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}$")
TAG_REGEX: Pattern[str] = re.compile(r"^[A-Z0-9_]+$")
URL_PATTERN: Pattern[str] = re.compile(r"^https?://.*$")
USERNAME_PATTERN: Pattern[str] = re.compile(r"^@[a-zA-Z0-9_]{5,32}$")
DATETIME_FORMAT: Final[str] = "%d.%m.%Y %H:%M:%S"

T_ME: Final[str] = "https://t.me/"
API_V1: Final[str] = "/api/v1"
BOT_WEBHOOK_PATH: Final[str] = "/telegram"
PAYMENTS_WEBHOOK_PATH: Final[str] = "/payments"
REMNAWAVE_WEBHOOK_PATH: Final[str] = "/remnawave"
REPOSITORY: Final[str] = "https://github.com/snoups/remnashop"

TIMEZONE: Final[timezone] = timezone.utc
REMNASHOP_PREFIX: Final[str] = "rs_"
PURCHASE_PREFIX: Final[str] = "purchase_"
PURCHASE_PERIODS: Final[str] = "periods"
PURCHASE_PLANS: Final[str] = "plans"
GOTO_PREFIX: Final[str] = "gt_"
ENCRYPTED_PREFIX: Final[str] = "enc_"
REFERRAL_PREFIX: Final[str] = "ref_"
SOURCE_PREFIX: Final[str] = "source-"
AFFILIATE_PREFIX: Final[str] = "aff-"
CANCEL_SURVEY_PREFIX: Final[str] = "cs:"
SETUP_CHECKIN_PREFIX: Final[str] = "sck:"
SOURCE_SURVEY_PREFIX: Final[str] = "sq:"
PAYMENT_NUDGE_PREFIX: Final[str] = "pn:"
RECOVERY_OFFER_PREFIX: Final[str] = "ro:"
DEDICATED_IP_PREFIX: Final[str] = "dip:"
SUPPORT_PREFIX: Final[str] = "support:"
SUPPORT_REPLY: Final[str] = "support:reply"
SUPPORT_CHAT_KEY: Final[str] = "support_chat"
OUTAGE_NOTICE_PREFIX: Final[str] = "out:"
# TV pairing (COM-202): /start tv-<CODE> deep link from the TV's QR code, then the
# confirm button tvp:<CODE> and the cancel button tvx.
TV_PAIR_PREFIX: Final[str] = "tv-"
TV_PAIR_CONFIRM_PREFIX: Final[str] = "tvp:"
TV_PAIR_CANCEL: Final[str] = "tvx"
WEB_LINK_PREFIX: Final[str] = "link-"
WEB_LINK_CONFIRM_PREFIX: Final[str] = "wlk:"
WEB_LINK_CANCEL: Final[str] = "wlx"

IMPORTED_TAG: Final[str] = "IMPORTED"

MIDDLEWARE_DATA_KEY: Final[str] = "middleware_data"
CONTAINER_KEY: Final[str] = "dishka_container"
CONFIG_KEY: Final[str] = "config"
USER_KEY: Final[str] = "user"
IS_SUPER_DEV_KEY: Final[str] = "is_super_dev"

TIME_1M: Final[int] = 60
TIME_5M: Final[int] = TIME_1M * 5
TIME_10M: Final[int] = TIME_1M * 10
TIME_24H: Final[int] = 60 * 60 * 24

RECENT_REGISTERED_MAX_COUNT: Final[int] = 25
RECENT_ACTIVITY_MAX_COUNT: Final[int] = 25

BATCH_SIZE: Final[int] = 20
BATCH_DELAY: Final[int] = 1

TASKIQ_WORKER_METRICS_PORT: Final[int] = 9090
