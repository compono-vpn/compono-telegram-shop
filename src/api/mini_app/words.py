"""Every word of the mini app in one language. `{price}` and the like are filled in by the app."""

from src.core.i18n.texts import t

WORDS = {
    "trial": "btn-menu-trial",
    "plans": "btn-menu-plans",
    "devices": "btn-menu-devices",
    "invite": "btn-menu-invite",
    "support": "btn-menu-support",
    "trial_on": "app-trial-on",
    "plan": "app-plan",
    "plan_gone": "app-plan-gone",
    "plans_unavailable": "app-plans-unavailable",
    "period": "app-period",
    "next": "app-next",
    "discount": "app-discount",
    "method": "app-method",
    "methods_unavailable": "app-methods-unavailable",
    "pay": "app-pay",
    "crypto_note": "app-crypto-note",
    "open_bot": "app-open-bot",
    "waiting": "app-waiting",
    "waiting_note": "app-waiting-note",
    "open_payment": "app-open-payment",
    "not_paid": "app-not-paid",
    "paid": "app-paid",
    "turning_on": "app-turning-on",
    "connect_left": "app-connect-left",
    "connect_more": "btn-menu-connect-more",
    "other_device": "app-other-device",
    "this_device": "app-this-device",
    "copy_link": "btn-menu-invite-copy",
    "link_copied": "app-link-copied",
    "home": "app-home",
    "devices_count": "app-devices-count",
    "devices_empty": "app-devices-empty",
    "disconnect": "app-disconnect",
    "disconnect_ask": "app-disconnect-ask",
    "proxy": "app-proxy",
    "loading": "app-loading",
    "retry": "app-retry",
    # Named like the `detail` of the error answers.
    "free_in_bot": "app-free-in-bot",
    "start_the_bot": "app-error-start",
    "closed": "app-error-closed",
    "purchases_closed": "app-error-purchases",
    "plan_not_offered": "app-error-plan",
    "method_not_offered": "app-error-method",
    "payment_failed": "app-error-payment",
    "price_changed": "app-error-price",
    "trial_used": "app-error-trial-used",
    "trial_unavailable": "app-error-trial",
    "expired": "app-error-expired",
    "unauthorized": "app-error-unauthorized",
    "network": "app-error-network",
}
PLACES = {name: f"{{{name}}}" for name in ("price", "percent", "used", "limit", "device")}


def words() -> dict[str, str]:
    return {name: t(key, price_from=False, **PLACES) for name, key in WORDS.items()}
