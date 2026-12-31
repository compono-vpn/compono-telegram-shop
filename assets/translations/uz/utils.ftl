space = {" "}
empty = { "!empty!" }
unlimited = ∞
unknown = —
unit-unlimited = { $value ->
    [-1] { unlimited }
    [0] { unlimited }
    *[other] { $value }
}
payment-invoice-description = { purchase-type }: { $name } obunasi, { $duration }
contact-support-help = Assalomu alaykum! Menga yordam kerak.
contact-support-paysupport = Assalomu alaykum! Pulni qaytarishni soʻramoqchiman.
contact-support-withdraw-points = Assalomu alaykum! Ballarni almashtirishni soʻramoqchiman.
cmd-start = Botni qayta ishga tushirish
cmd-paysupport = Pulni qaytarish
cmd-help = Yordam
referral-invite-message =
    { space }
    🚀 Salom! Barqaror va tez VPN kerakmi?

    Mening havolam orqali birinchi toʻlovga { $invitee_discount }% chegirma olasiz.
    Agar 3 oy yoki bir yil uchun toʻlasangiz, menga { $long_referrer_days } kunlik VPN qoʻshiladi.

    ↘️ SHU YERNI BOSING VA BEPUL SINAB KOʻRING!
    { $url }
app-invite-message = Tez va barqaror VPN. Shu havola orqali birinchi toʻlovga { $invitee_discount }% chegirma.
frg-user =
    <blockquote>
    • <b>ID</b>: <code>{ $user_id }</code>
    • <b>Ism</b>: { $user_name }
    { $personal_discount ->
    [0] { empty }
    *[HAS] • <b>Chegirmangiz</b>: { $personal_discount }%
    }
    { $loyalty_discount ->
    [0] { empty }
    *[HAS] • <b>Doimiy mijoz chegirmasi</b>: { $loyalty_discount }%
    }
    { $is_beta_tester ->
    [1] • <b>Beta-tester</b>: Ha
    *[0] { empty }
    }
    </blockquote>
frg-subscription-details =
    <blockquote>
    • <b>ID</b>: <code>{ $subscription_id }</code>
    • <b>Holati</b>: { subscription-status }
    • <b>Trafik</b>: { $traffic_used } / { $traffic_limit }
    • <b>Qurilmalar limiti</b>: { $device_limit }
    • <b>Qoldi</b>: { $expire_time }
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
unit-second = { $value } soniya
unit-minute = { $value } daqiqa
unit-hour = { $value } soat
unit-day = { $value } kun
unit-month = { $value } oy
unit-year = { $value } yil
plan-type = { $plan_type ->
    [TRAFFIC] Trafik
    [DEVICES] Qurilmalar
    [BOTH] Trafik + qurilmalar
    [UNLIMITED] Cheksiz
    [PROXY] Proksi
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
    [PLATEGA_CRYPTO] 🪙 Kriptovalyuta
    [PLAIDLY] 🪙 Kriptovalyuta
    [MANUAL_GRANT] 🎁 Compono sovgʻasi
    *[OTHER] { $gateway_type }
}
gateway-name = { $gateway_type ->
    [PLATEGA] SBP
    [PLAIDLY] Kriptovalyuta
    *[OTHER] { gateway-type }
}
payment-by = { $gateway_type ->
    [PLATEGA] SBP orqali toʻlov
    [TELEGRAM_STARS] Stars bilan toʻlov
    [PLAIDLY] Kriptovalyuta bilan toʻlov
    *[OTHER] { gateway-type }
}
subscription-status = { $subscription_status ->
    [ACTIVE] Faol
    [DISABLED] Toʻxtatilgan
    [LIMITED] Trafik tugagan
    [EXPIRED] Muddati tugagan
    [DELETED] Oʻchirilgan
    *[OTHER] { $subscription_status }
}
purchase-type = { $purchase_type ->
    [NEW] Sotib olish
    [RENEW] Uzaytirish
    [CHANGE] Tarifni almashtirish
    *[OTHER] { $purchase_type }
}
