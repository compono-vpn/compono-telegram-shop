space = {" "}
empty = { "!empty!" }
unlimited = ∞
unknown = —
unit-unlimited = { $value ->
    [-1] { unlimited }
    [0] { unlimited }
    *[other] { $value }
}
payment-invoice-description = { purchase-type } підписки { $name } на { $duration }
contact-support-help = Вітаю! Мені потрібна допомога.
contact-support-paysupport = Вітаю! Хочу подати запит на повернення коштів.
contact-support-withdraw-points = Вітаю! Хочу подати запит на обмін балів.
cmd-start = Перезапустити бота
cmd-paysupport = Повернення коштів
cmd-help = Допомога
referral-invite-message =
    { space }
    🚀 Привіт! Хочеш стабільний і швидкий VPN?

    За моїм посиланням у тебе буде знижка { $invitee_discount }% на першу оплату.
    Якщо оплатиш 3 місяці або рік, мені додадуть { $long_referrer_days } днів VPN.

    ↘️ ТИСНИ СЮДИ Й СПРОБУЙ БЕЗКОШТОВНО!
    { $url }
app-invite-message = Швидкий і стабільний VPN. За цим посиланням знижка { $invitee_discount }% на першу оплату.
frg-user =
    <blockquote>
    • <b>ID</b>: <code>{ $user_id }</code>
    • <b>Ім’я</b>: { $user_name }
    { $personal_discount ->
    [0] { empty }
    *[HAS] • <b>Ваша знижка</b>: { $personal_discount }%
    }
    { $loyalty_discount ->
    [0] { empty }
    *[HAS] • <b>Знижка постійного клієнта</b>: { $loyalty_discount }%
    }
    { $is_beta_tester ->
    [1] • <b>Бета-тестер</b>: Так
    *[0] { empty }
    }
    </blockquote>
frg-subscription-details =
    <blockquote>
    • <b>ID</b>: <code>{ $subscription_id }</code>
    • <b>Статус</b>: { subscription-status }
    • <b>Трафік</b>: { $traffic_used } / { $traffic_limit }
    • <b>Ліміт пристроїв</b>: { $device_limit }
    • <b>Залишилося</b>: { $expire_time }
    </blockquote>
frg-currency-suffix = { $currency ->
    [USDT] { " " }USDT
    *[other] { $currency }
    }
unit-byte = { $value } Б
unit-kilobyte = { $value } КБ
unit-megabyte = { $value } МБ
unit-gigabyte = { $value } ГБ
unit-terabyte = { $value } ТБ
unit-second = { $value } с
unit-minute = { $value } хв
unit-hour = { $value } год
unit-day = { $value } { $value ->
    [one] день
    [few] дні
    *[many] днів
}
unit-month = { $value } { $value ->
    [one] місяць
    [few] місяці
    *[many] місяців
}
unit-year = { $value } { $value ->
    [one] рік
    [few] роки
    *[many] років
}
plan-type = { $plan_type ->
    [TRAFFIC] Трафік
    [DEVICES] Пристрої
    [BOTH] Трафік + пристрої
    [UNLIMITED] Безлімітний
    [PROXY] Проксі
    *[OTHER] { $plan_type }
}
gateway-type = { $gateway_type ->
    [TELEGRAM_STARS] Telegram Stars
    [YOOKASSA] ЮKassa
    [YOOMONEY] ЮMoney
    [CRYPTOMUS] Cryptomus
    [HELEKET] Heleket
    [URLPAY] UrlPay
    [PLATEGA] 💳 СБП
    [PLATEGA_CRYPTO] 🪙 Криптовалюта
    [PLAIDLY] 🪙 Криптовалюта
    [MANUAL_GRANT] 🎁 Подарунок від Compono
    *[OTHER] { $gateway_type }
}
gateway-name = { $gateway_type ->
    [PLATEGA] СБП
    [PLAIDLY] Криптовалюта
    *[OTHER] { gateway-type }
}
payment-by = { $gateway_type ->
    [PLATEGA] Оплата через СБП
    [TELEGRAM_STARS] Оплата зірками
    [PLAIDLY] Оплата криптовалютою
    *[OTHER] { gateway-type }
}
subscription-status = { $subscription_status ->
    [ACTIVE] Активна
    [DISABLED] Вимкнена
    [LIMITED] Трафік вичерпано
    [EXPIRED] Закінчилася
    [DELETED] Видалена
    *[OTHER] { $subscription_status }
}
purchase-type = { $purchase_type ->
    [NEW] Купівля
    [RENEW] Подовження
    [CHANGE] Зміна
    *[OTHER] { $purchase_type }
}
