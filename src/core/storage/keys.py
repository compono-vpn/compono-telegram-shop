from uuid import UUID

from src.core.storage.key_builder import StorageKey


class WebhookLockKey(StorageKey, prefix="webhook_lock"):
    bot_id: int


class PurchaseIdempotencyKey(StorageKey, prefix="purchase_idem"):
    """Guards purchase/renew/change taskiq tasks against re-mutating
    Remnawave (or re-applying renew/change expiry) when a task for the
    same payment is retried or re-delivered after a mid-task crash."""

    payment_id: UUID


class TrialIdempotencyKey(StorageKey, prefix="trial_idem"):
    """Guards trial_subscription_task against provisioning a second
    Remnawave user when retried/re-delivered for the same telegram user."""

    telegram_id: int


class SyncRunningKey(StorageKey, prefix="sync_running"): ...


class AccessWaitListKey(StorageKey, prefix="access_wait_list"): ...


class RecentActivityUsersKey(StorageKey, prefix="recent_activity_users"): ...


class NotificationDedupKey(StorageKey, prefix="ntf_dedup"):
    telegram_id: int
    ntf_type: str


class PendingNotConnectedRemindersKey(StorageKey, prefix="pending_not_connected"): ...


class PendingSetupRemindersKey(StorageKey, prefix="pending_setup_24h"): ...


class SetupFetchWatchKey(StorageKey, prefix="setup_fetch_watch"): ...


class PendingSetupCheckinsKey(StorageKey, prefix="pending_setup_checkin"): ...


class PendingCancelSurveyChecksKey(StorageKey, prefix="pending_cancel_survey"): ...


class CancelSurveySentKey(StorageKey, prefix="cancel_survey_sent"):
    """Guards the cancel-reason survey sweep against sending a second
    prompt for the same transaction (SETNX, 90d TTL)."""

    payment_id: UUID


class CancelSurveyAnswerKey(StorageKey, prefix="cancel_survey"):
    """Redis hash storing the recorded answer for a cancel-reason survey."""

    payment_id: UUID


class SupportChatKey(StorageKey, prefix="support_chat"):
    telegram_id: int


class OldKeyboardRemovedKey(StorageKey, prefix="old_keyboard_removed"):
    telegram_id: int


class SupportReplyKey(StorageKey, prefix="support_reply"):
    message_id: int


class CancelSurveyAwaitingTextKey(StorageKey, prefix="cancel_survey_awaiting_text"):
    """Marks a user as mid-reply to the survey's free-text ('Другое') prompt."""

    telegram_id: int


class SourceSurveyAnsweredKey(StorageKey, prefix="source_survey_answered"):
    """Collapses a double tap on the source survey into one stored answer."""

    telegram_id: int


class DedicatedIpChoiceKey(StorageKey, prefix="dedicated_ip_choice"):
    """Collapses a double tap on a dedicated IP country button into one choice."""

    telegram_id: int


class OutageStateKey(StorageKey, prefix="outage_state"):
    """Which servers are down since when, and the open incident."""


class OutageLockKey(StorageKey, prefix="outage_lock"): ...


class DeadServerStateKey(StorageKey, prefix="dead_server_state"):
    """Which servers are dead since when, and the one that was taken out of the list."""


class DeadServerLockKey(StorageKey, prefix="dead_server_lock"): ...


class OutageDecisionKey(StorageKey, prefix="outage_decision"):
    """The owner's tap on one notice; the first tap counts."""

    incident_id: int
    kind: str


class OutageDeliveredKey(StorageKey, prefix="outage_delivered"):
    """Who was already sent one notice, and whether it reached them."""

    incident_id: int
    kind: str


class PriceNoticeLockKey(StorageKey, prefix="price_notice_lock"): ...


class PriceNoticeReachedKey(StorageKey, prefix="price_notice_reached"):
    """How many people one round of the price notices reached so far."""

    round_name: str


class PriceNoticeDoneKey(StorageKey, prefix="price_notice_done"):
    """A finished round, or one the owner was already told about ("late", "blocked")."""

    round_name: str
    what: str


class ServerNoticeLockKey(StorageKey, prefix="server_notice_lock"): ...


class PriceNoticeReadyKey(StorageKey, prefix="price_notice_ready"):
    """The daily readiness check of the price notices."""


class PendingPaymentNudgesKey(StorageKey, prefix="pending_payment_nudge"): ...


class PendingRecoveryOffersKey(StorageKey, prefix="pending_recovery_offer"): ...


class PaymentNudgeDataKey(StorageKey, prefix="payment_nudge_data"):
    """What the nudge message needs: payment link, plan name, price (2 days)."""

    payment_id: str


class PaymentNudgeLatestKey(StorageKey, prefix="payment_nudge_latest"):
    """The user's newest payment; older pending ones stay silent."""

    telegram_id: int


class PaymentNudgeSentKey(StorageKey, prefix="payment_nudge_sent"):
    """One nudge per payment, ever (SETNX)."""

    payment_id: str


class PaymentNudgeUserKey(StorageKey, prefix="payment_nudge_user"):
    """At most one nudge per user in a 30 minute window (SETNX)."""

    telegram_id: int
