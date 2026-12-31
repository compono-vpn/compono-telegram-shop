space = {" "}
empty = { "!empty!" }
unlimited = ∞
unknown = —
unit-unlimited = { $value ->
    [-1] { unlimited }
    [0] { unlimited }
    *[other] { $value }
}
payment-invoice-description = { $name } жазылымы: { purchase-type }, { $duration }
contact-support-help = Сәлеметсіз бе! Маған көмек керек.
contact-support-paysupport = Сәлеметсіз бе! Ақшамды қайтаруды сұрағым келеді.
contact-support-withdraw-points = Сәлеметсіз бе! Балдарымды айырбастауды сұрағым келеді.
cmd-start = Ботты қайта іске қосу
cmd-paysupport = Ақшаны қайтару
cmd-help = Көмек
referral-invite-message =
    { space }
    🚀 Сәлем! Тұрақты әрі жылдам VPN керек пе?

    Менің сілтемеммен алғашқы төлемге { $invitee_discount }% жеңілдік аласыз.
    3 айға немесе бір жылға төлесеңіз, маған { $long_referrer_days } күндік VPN қосылады.

    ↘️ ОСЫНДА БАСЫП, ТЕГІН БАЙҚАП КӨРІҢІЗ!
    { $url }
app-invite-message = Жылдам әрі тұрақты VPN. Осы сілтемемен алғашқы төлемге { $invitee_discount }% жеңілдік.
frg-user =
    <blockquote>
    • <b>ID</b>: <code>{ $user_id }</code>
    • <b>Аты</b>: { $user_name }
    { $personal_discount ->
    [0] { empty }
    *[HAS] • <b>Жеңілдігіңіз</b>: { $personal_discount }%
    }
    { $loyalty_discount ->
    [0] { empty }
    *[HAS] • <b>Тұрақты клиент жеңілдігі</b>: { $loyalty_discount }%
    }
    { $is_beta_tester ->
    [1] • <b>Бета-тестер</b>: Иә
    *[0] { empty }
    }
    </blockquote>
frg-subscription-details =
    <blockquote>
    • <b>ID</b>: <code>{ $subscription_id }</code>
    • <b>Күйі</b>: { subscription-status }
    • <b>Трафик</b>: { $traffic_used } / { $traffic_limit }
    • <b>Құрылғы лимиті</b>: { $device_limit }
    • <b>Қалды</b>: { $expire_time }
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
unit-second = { $value } секунд
unit-minute = { $value } минут
unit-hour = { $value } сағат
unit-day = { $value } күн
unit-month = { $value } ай
unit-year = { $value } жыл
plan-type = { $plan_type ->
    [TRAFFIC] Трафик
    [DEVICES] Құрылғылар
    [BOTH] Трафик + құрылғылар
    [UNLIMITED] Шектеусіз
    [PROXY] Прокси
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
    [MANUAL_GRANT] 🎁 Compono сыйлығы
    *[OTHER] { $gateway_type }
}
gateway-name = { $gateway_type ->
    [PLATEGA] СБП
    [PLAIDLY] Криптовалюта
    *[OTHER] { gateway-type }
}
payment-by = { $gateway_type ->
    [PLATEGA] СБП арқылы төлеу
    [TELEGRAM_STARS] Жұлдызбен төлеу
    [PLAIDLY] Криптовалютамен төлеу
    *[OTHER] { gateway-type }
}
subscription-status = { $subscription_status ->
    [ACTIVE] Белсенді
    [DISABLED] Өшірулі
    [LIMITED] Трафик таусылды
    [EXPIRED] Аяқталды
    [DELETED] Жойылды
    *[OTHER] { $subscription_status }
}
purchase-type = { $purchase_type ->
    [NEW] Сатып алу
    [RENEW] Ұзарту
    [CHANGE] Ауыстыру
    *[OTHER] { $purchase_type }
}
