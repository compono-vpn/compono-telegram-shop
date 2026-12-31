from loguru import logger
from prometheus_client import Counter, Gauge, Histogram, start_http_server

UPDATE_PROCESSING_TIME = Histogram(
    "bot_update_processing_seconds",
    "Time spent processing a Telegram update end-to-end",
    ["update_type"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

MIDDLEWARE_PROCESSING_TIME = Histogram(
    "bot_middleware_processing_seconds",
    "Time spent in each middleware",
    ["middleware"],
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0),
)

UPDATES_TOTAL = Counter(
    "bot_updates_total",
    "Total number of Telegram updates received",
    ["update_type"],
)

ERRORS_TOTAL = Counter(
    "bot_errors_total",
    "Total number of unexpected errors",
    ["error_type", "source"],
)

THROTTLED_REQUESTS_TOTAL = Counter(
    "bot_throttled_requests_total",
    "Total number of throttled user requests",
)

NEW_USERS_TOTAL = Counter(
    "bot_new_users_total",
    "Total number of new user registrations",
)

NEW_USERS_BY_CHANNEL_TOTAL = Counter(
    "bot_new_users_by_channel_total",
    "New user registrations by first-touch acquisition channel",
    ["channel"],
)

SCREEN_VIEWS_TOTAL = Counter(
    "bot_screen_views_total",
    "Times a step on the way to payment was shown",
    ["screen", "audience"],
)

PAYMENT_WEBHOOK_PROCESSING_TIME = Histogram(
    "payment_webhook_processing_seconds",
    "Time spent processing payment webhooks",
    ["gateway_type"],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)

PAYMENT_WEBHOOK_ERRORS_TOTAL = Counter(
    "payment_webhook_errors_total",
    "Total number of payment webhook errors",
    ["gateway_type"],
)

TASKIQ_TASK_DURATION = Histogram(
    "taskiq_task_duration_seconds",
    "Time spent executing taskiq tasks",
    ["task_name"],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0),
)

TASKIQ_TASK_ERRORS_TOTAL = Counter(
    "taskiq_task_errors_total",
    "Total number of taskiq task errors",
    ["task_name", "error_type"],
)

BOT_INFO = Gauge(
    "bot_info",
    "Bot version information",
    ["version"],
)

EXPERIMENT_EXPOSURES_TOTAL = Counter(
    "bot_experiment_exposures_total",
    "Distinct users first exposed to an experiment variant",
    ["experiment", "variant"],
)

EXPERIMENT_CONVERSIONS_TOTAL = Counter(
    "bot_experiment_conversions_total",
    "Experiment conversion events by variant",
    ["experiment", "variant", "event"],
)

ESTIMAND_RUNTIME_STATE = Gauge(
    "bot_estimand_runtime_state",
    "Current Estimand runtime state",
    ["state"],
)

ESTIMAND_CLIENT_FAILURES_TOTAL = Counter(
    "bot_estimand_client_failures_total",
    "Total Estimand client failures by operation and fallback path",
    ["operation", "fallback"],
)

ESTIMAND_CIRCUIT_OPENS_TOTAL = Counter(
    "bot_estimand_circuit_opens_total",
    "Total number of times the Estimand circuit breaker opened",
    ["operation"],
)

KAFKA_CONSUMER_UP = Gauge(
    "kafka_consumer_up",
    "Whether a Kafka consumer's consume loop is currently running (1) or down/restarting (0)",
    ["consumer"],
)

KAFKA_CONSUMER_RESTARTS_TOTAL = Counter(
    "kafka_consumer_restarts_total",
    "Total number of times a Kafka consumer's consume loop crashed and was restarted",
    ["consumer"],
)

KAFKA_CONSUMER_DISCARDED_MESSAGES_TOTAL = Counter(
    "kafka_consumer_discarded_messages_total",
    "Kafka messages committed without delivery because they are deterministically invalid",
    ["consumer", "reason"],
)


SETUP_CHECKIN_ANSWERS_TOTAL = Counter(
    "bot_setup_checkin_answers_total",
    "Answers to the post-setup 'did it connect?' check-in",
    ["answer"],
)

CANCEL_SURVEY_SENT_TOTAL = Counter(
    "bot_cancel_survey_sent_total",
    "Cancel-reason survey prompts sent, by payment gateway",
    ["gateway"],
)

CANCEL_SURVEY_ANSWERS_TOTAL = Counter(
    "bot_cancel_survey_answers_total",
    "Cancel-reason survey answers, by reason and payment gateway",
    ["reason", "gateway"],
)

PAYMENT_NUDGE_SENT_TOTAL = Counter(
    "bot_payment_nudge_sent_total",
    "Nudges sent about a payment still pending 5 minutes after creation, by gateway",
    ["gateway"],
)

RECOVERY_OFFER_SENT_TOTAL = Counter(
    "bot_recovery_offer_sent_total",
    "30% first-month offers sent, by trigger (payment, trial_expired)",
    ["source"],
)

RECOVERY_OFFER_ACCEPTED_TOTAL = Counter(
    "bot_recovery_offer_accepted_total",
    "30% first-month offer button taps that opened checkout, by trigger",
    ["source"],
)

SOURCE_SURVEY_SENT_TOTAL = Counter(
    "bot_source_survey_sent_total",
    "'How did you find us?' prompts sent to users who arrived without a source tag",
)

STARS_RECONCILE_TOTAL = Counter(
    "bot_stars_reconcile_total",
    "Stars payments the reconciler settled or reported, by outcome",
    ["outcome"],
)

SOURCE_SURVEY_ANSWERS_TOTAL = Counter(
    "bot_source_survey_answers_total",
    "'How did you find us?' answers, by option",
    ["answer"],
)

DEDICATED_IP_OFFERED_TOTAL = Counter(
    "bot_dedicated_ip_offered_total",
    "Country prompts for the Ultra dedicated IP sent after a payment",
)

DEDICATED_IP_CHOSEN_TOTAL = Counter(
    "bot_dedicated_ip_chosen_total",
    "Dedicated IP country choices, by country",
    ["country"],
)

WEB_LINK_TOTAL = Counter(
    "bot_web_link_total",
    "Linking a website purchase in the bot: offered, cancelled, and each claim result",
    ["result"],
)
TV_PAIR_TOTAL = Counter(
    "bot_tv_pair_total",
    "TV pairing steps in the bot: offered (/start tv-), cancelled, and each claim result",
    ["result"],
)


def start_metrics_server(port: int) -> None:
    """Expose the process-local Prometheus registry over HTTP.

    The taskiq worker process (where the Kafka consumers run) has no other
    HTTP surface, so consumer liveness metrics would otherwise be registered
    but never scrapeable. Safe to call unconditionally: failures (e.g. the
    port already bound) are logged, never raised, so they can't block worker
    startup.
    """
    try:
        start_http_server(port)
        logger.info(f"Metrics HTTP server listening on port {port}")
    except OSError:
        logger.warning(f"Could not start metrics HTTP server on port {port}")


HELP_TOPICS_TOTAL = Counter(
    "bot_help_topics_total",
    "Help menu: topics opened and marked as solved by the customer",
    ["topic", "result"],
)

SUPPORT_MESSAGES_TOTAL = Counter(
    "bot_support_messages_total",
    "Support chat in the bot: customer messages and delivered answers",
    ["result"],
)

USER_LANGUAGES_TOTAL = Counter(
    "bot_user_languages_total",
    "Customers by the language set in Telegram and the language of the bot, once a week each",
    ["telegram", "shown"],
)
