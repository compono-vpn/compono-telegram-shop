space = {" "}
empty = { "!empty!" }
unlimited = ∞
unknown = —
unit-unlimited = { $value ->
    [-1] { unlimited }
    [0] { unlimited }
    *[other] { $value }
}
payment-invoice-description = { purchase-type }: { $name } subscription for { $duration }
contact-support-help = Hello! I need help.
contact-support-paysupport = Hello! I would like to request a refund.
contact-support-withdraw-points = Hello! I would like to exchange my points.
cmd-start = Restart the bot
cmd-paysupport = Refund
cmd-help = Help
referral-invite-message =
    { space }
    🚀 Hi! Want a stable and fast VPN?

    With my link you get { $invitee_discount }% off your first payment.
    If you pay for 3 months or a year, I will get { $long_referrer_days } days of VPN.
    
    ↘️ TAP HERE AND TRY IT FOR FREE!
    { $url }
app-invite-message = A fast and stable VPN. This link gives you { $invitee_discount }% off the first payment.
frg-user =
    <blockquote>
    • <b>ID</b>: <code>{ $user_id }</code>
    • <b>Name</b>: { $user_name }
    { $personal_discount ->
    [0] { empty }
    *[HAS] • <b>Your discount</b>: { $personal_discount }%
    }
    { $loyalty_discount ->
    [0] { empty }
    *[HAS] • <b>Loyal customer discount</b>: { $loyalty_discount }%
    }
    { $is_beta_tester ->
    [1] • <b>Beta tester</b>: Yes
    *[0] { empty }
    }
    </blockquote>
frg-subscription-details =
    <blockquote>
    • <b>ID</b>: <code>{ $subscription_id }</code>
    • <b>Status</b>: { subscription-status }
    • <b>Data</b>: { $traffic_used } / { $traffic_limit }
    • <b>Device limit</b>: { $device_limit }
    • <b>Time left</b>: { $expire_time }
    </blockquote>
frg-currency-suffix = { $currency ->
    [USDT] { " " }USDT
    *[other] { $currency }
    }
unit-byte = { $value } B
unit-kilobyte = { $value } KB
unit-megabyte = { $value } MB
unit-gigabyte = { $value } GB
unit-terabyte = { $value } TB
unit-second = { $value } { $value ->
    [one] second
    *[other] seconds
}
unit-minute = { $value } { $value ->
    [one] minute
    *[other] minutes
}
unit-hour = { $value } { $value ->
    [one] hour
    *[other] hours
}
unit-day = { $value } { $value ->
    [one] day
    *[other] days
}
unit-month = { $value } { $value ->
    [one] month
    *[other] months
}
unit-year = { $value } { $value ->
    [one] year
    *[other] years
}
plan-type = { $plan_type -> 
    [TRAFFIC] Data
    [DEVICES] Devices
    [BOTH] Data + devices
    [UNLIMITED] Unlimited
    [PROXY] Proxy
    *[OTHER] { $plan_type }
}
gateway-type = { $gateway_type ->
    [TELEGRAM_STARS] Telegram Stars
    [YOOKASSA] YooKassa
    [YOOMONEY] YooMoney
    [CRYPTOMUS] Cryptomus
    [HELEKET] Heleket
    [URLPAY] UrlPay
    [PLATEGA] 💳 SBP
    [PLATEGA_CRYPTO] 🪙 Crypto
    [PLAIDLY] 🪙 Crypto
    [MANUAL_GRANT] 🎁 Gift from Compono
    *[OTHER] { $gateway_type }
}
gateway-name = { $gateway_type ->
    [PLATEGA] SBP
    [PLAIDLY] Crypto
    *[OTHER] { gateway-type }
}
payment-by = { $gateway_type ->
    [PLATEGA] Payment with SBP
    [TELEGRAM_STARS] Payment with Stars
    [PLAIDLY] Payment with crypto
    *[OTHER] { gateway-type }
}
subscription-status = { $subscription_status ->
    [ACTIVE] Active
    [DISABLED] Disabled
    [LIMITED] No data left
    [EXPIRED] Ended
    [DELETED] Deleted
    *[OTHER] { $subscription_status }
}
purchase-type = { $purchase_type ->
    [NEW] Purchase
    [RENEW] Renewal
    [CHANGE] Change
    *[OTHER] { $purchase_type }
}
