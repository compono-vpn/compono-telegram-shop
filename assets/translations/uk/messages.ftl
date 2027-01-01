msg-ruble-payments-note = <i>Оплата в рублях зараз недоступна. Якщо хочете оплатити в рублях — натисніть «Написати людині».</i>
msg-beta-tester-enrolled =
    🧪 <b>Готово — ви тепер бета-тестер Compono!</b>

    Ми підключили вам ранній доступ до нових протоколів і функцій, зокрема Hysteria2.

    Оновіть профіль підписки у VPN-застосунку, щоб нові підключення з’явилися в списку.
msg-beta-tester-already-enrolled =
    🧪 <b>Ви вже берете участь у програмі бета-тестування.</b>

    Ранній доступ активний. Якщо Hysteria2 ще не відображається, оновіть профіль підписки у VPN-застосунку.
msg-beta-tester-ineligible =
    🧪 Бета-тестування доступне користувачам з активною оплаченою підпискою.

    Оформіть або подовжте підписку й натисніть кнопку ще раз.
msg-cancel-survey-other-prompt = ✍️ Напишіть у двох словах, що сталося — ми прочитаємо.
msg-cancel-survey-thanks = 🙏 Дякуємо за відповідь! Врахуємо це.
msg-cancel-survey-already-answered = Ви вже відповіли, дякуємо!
msg-tv-pair-confirm =
    📺 <b>Підключити телевізор?</b>

    Код <code>{ $code }</code>. Натисніть, лише якщо цей код зараз на екрані вашого телевізора.
msg-tv-pair-attached = ✅ Готово. Телевізор попросить підтвердити підключення — підтвердьте його пультом.
msg-tv-pair-no-subscription =
    📺 Для телевізора потрібна активна підписка.

    Оформіть її та натисніть «Підключити» ще раз. Код <code>{ $code }</code> діє 10 хвилин із моменту появи на екрані.
msg-tv-pair-expired = ⌛ Код застарів. Оновіть його на телевізорі та відскануйте знову.
msg-tv-pair-used = Цей код уже використано.
msg-tv-pair-rate-limited = Забагато спроб, зачекайте кілька хвилин.
msg-tv-pair-failed = Не вдалося підключити телевізор. Спробуйте ще раз.
msg-tv-pair-cancelled = Скасовано. Телевізор не підключено.
msg-web-link-confirm =
    🔗 <b>Прив’язати підписку до цього Telegram?</b>

    Вона з’явиться в боті: тут можна буде підключити пристрої, подовжити її та отримувати нагадування. Натисніть, лише якщо це ваша покупка.
msg-web-link-done = ✅ Готово. Підписку прив’язано до цього Telegram.
msg-web-link-not-found = ⌛ Посилання не підійшло: воно застаріло або підписка за ним більше не діє. Напишіть у підтримку, допоможемо.
msg-web-link-used = Цю підписку вже прив’язано до іншого Telegram. Якщо це були не ви, напишіть у підтримку.
msg-web-link-active-subscription = У боті у вас уже є активна підписка, тому другу ми не прив’язали. Обидві й далі працюють. Щоб об’єднати їх, напишіть у підтримку.
msg-web-link-email-unconfirmed = Підписку на цю пошту оформили раніше, тому потрібно переконатися, що пошта ваша. Напишіть у підтримку, вказавши цю пошту, і ми прив’яжемо підписку. Доступ за вашим посиланням працює, як і раніше.
msg-web-link-failed = Не вдалося прив’язати підписку. Спробуйте ще раз.
msg-web-link-cancelled = Скасовано. Підписку не прив’язано.
msg-recovery-offer-unavailable = Пропозиція вже недоступна.
msg-recovery-offer-failed = Не вдалося відкрити пропозицію. Спробуйте ще раз.
msg-source-survey-thanks = 🙏 Дякуємо! Це нам допомагає.
msg-source-survey-already-answered = Ви вже відповіли, дякуємо!
msg-dedicated-ip-not-ultra = Виділений IP доступний у тарифі «Ультра».
msg-dedicated-ip-already = Країну вже вибрано: { $country ->
    [LT] 🇱🇹 Литва
    [SE] 🇸🇪 Швеція
    *[NL] 🇳🇱 Нідерланди
}
msg-main-menu =
    { $status ->
    [LIMITED] { $reset_time ->
        [0] { empty }
        *[HAS] Трафік оновиться через { $reset_time }. Не хочете чекати? Перейдіть на більший тариф.
        }
    *[OTHER] { empty }
    }
msg-menu-devices =
    { $devices_empty ->
    [1] Поки що порожньо. Підключіть VPN, і пристрій з’явиться тут.
    *[0] Щоб відключити пристрій, натисніть ❌ поруч із ним. Потрібно більше пристроїв? Змініть тариф.
    }
msg-menu-connect = В інструкції все крок за кроком. Якщо застосунок для VPN у вас уже є, візьміть лише посилання.
msg-menu-connect-more = Натисніть «QR-код» і наведіть на нього камеру іншого пристрою. Якщо застосунок для VPN там уже є, візьміть лише посилання.
msg-menu-connect-qr = Наведіть на код камеру іншого пристрою. Нікому його не надсилайте: за ним можна користуватися вашою підпискою.
msg-menu-connect-link =
    Ваше посилання для підключення:

    <code>{ $url }</code>

    Скопіюйте його та вставте в застосунок для VPN, наприклад Hiddify або v2rayNG. Нікому його не надсилайте: за ним можна користуватися вашою підпискою.
msg-menu-info = { frg-user }
msg-menu-invite =
    Надішліть другу своє посилання. Якщо друг оплатить 3 місяці або рік, ви отримаєте <b>{ $long_reward_amount } днів VPN</b>. Запрошувати можна й без власної підписки.

    Прийшли за посиланням: { $referrals }
    Оплатили: { $payments }
    { $reward_type ->
    [POINTS] Ваші бали: { $points }
    *[EXTRA_DAYS] { empty }
    }
msg-menu-invite-about =
    <b>🎁 Докладніше про винагороду</b>

    <b>✨ Як отримати винагороду:</b>
    <blockquote>
    { $accrual_strategy ->
    [ON_FIRST_PAYMENT] Винагорода нараховується за першу покупку підписки запрошеним користувачем.
    [ON_EACH_PAYMENT] Винагорода нараховується за кожну покупку або подовження підписки запрошеним користувачем.
    *[OTHER] { $accrual_strategy }
    }
    </blockquote>

    <b>🎟 Що отримує друг:</b>
    <blockquote>
    Знижку <b>{ $invitee_discount }%</b> на першу оплату за вашим посиланням.
    </blockquote>

    <b>💎 Що отримуєте ви:</b>
    <blockquote>
    Винагорода надходить, навіть якщо у вас немає власної підписки — у такому разі ми видаємо нову.

    { $max_level ->
    [1] За запрошених друзів: { $reward_level_1 }
    *[MORE]
    { $identical_reward ->
    [0]
    1️⃣ За ваших друзів: { $reward_level_1 }
    2️⃣ За запрошених вашими друзями: { $reward_level_2 }
    *[1]
    За ваших друзів і запрошених вашими друзями: { $reward_level_1 }
    }
    }
    Якщо друг оплатить тариф на <b>{ $long_reward_min_days }+ днів</b>, ви отримаєте <b>{ $long_reward_amount } днів</b> VPN.

    { $reward_strategy_type ->
    [AMOUNT] { $reward_type ->
        [POINTS] { space }
        [EXTRA_DAYS] <i>(Усі додаткові дні додаються до вашої поточної підписки)</i>
        *[OTHER] { $reward_type }
    }
    [PERCENT] { $reward_type ->
        [POINTS] <i>(Відсоток балів від вартості придбаної ними підписки)</i>
        [EXTRA_DAYS] <i>(Відсоток дод. днів від придбаної ними підписки)</i>
        *[OTHER] { $reward_type }
    }
    *[OTHER] { $reward_strategy_type }
    }
    </blockquote>
msg-invite-reward = { $value }{ $reward_strategy_type ->
    [AMOUNT] { $reward_type ->
        [POINTS] { space }{ $value ->
            [one] бал
            [few] бали
            *[many] балів
            }
        [EXTRA_DAYS] { space }дод. { $value ->
            [one] день
            [few] дні
            *[many] днів
            }
        *[OTHER] { $reward_type }
    }
    [PERCENT] % { $reward_type ->
        [POINTS] балів
        [EXTRA_DAYS] дод. днів
        *[OTHER] { $reward_type }
    }
    *[OTHER] { $reward_strategy_type }
    }
msg-subscription-new-success = Залишилося підключити VPN. Натисніть кнопку нижче, і відкриється інструкція.
msg-subscription-renew-success = Підписку подовжено на { $added_duration }.
msg-subscription-crypto-asset = <i>1 USDC або 1 USDT = 1 $.</i>
msg-subscription-confirm =
    { $crypto_asset ->
    [0] { empty }
    *[HAS] <b>Оплата в</b>: { $crypto_asset }

    <i>Надішліть рівно ту суму, яку вказано на сторінці оплати, і в тій самій мережі. Сторінка оплати закривається через годину після створення.</i>
    }

    { $purchase_type ->
    [CHANGE] { $endless ->
        [1] ⚠️ { change-note-endless }
        *[0] ⚠️ { change-note }
        }
    *[OTHER] { empty }
    }

    { $show_ruble_note ->
    [1] { msg-ruble-payments-note }
    *[0] { empty }
    }
msg-subscription-trial = Натисніть кнопку нижче, і відкриється інструкція.
msg-subscription-success =
    { $purchase_type ->
    [NEW] { msg-subscription-new-success }
    [RENEW] { msg-subscription-renew-success }
    [CHANGE] { msg-subscription-change-success }
    *[OTHER] { $purchase_type }
    }
msg-subscription-change-success = Готово, тепер у вас тариф «{ $plan_name }».
msg-proxy-confirm =
    <b>⭐ Pro-проксі на 30 днів</b>
    { $stars_only ->
    [1] <b>{ $price }</b>, оплата зірками Telegram.
    *[0] <b>{ $price }</b>.
    }

    Після оплати кнопка підключення з’явиться тут.

    { $stars_only ->
    [1] { msg-ruble-payments-note }
    *[0] { empty }
    }
msg-subscription-failed = Ми вже знаємо про помилку. Спробуйте ще раз за кілька хвилин або напишіть у підтримку.
msg-subscription-promocode = Напишіть промокод у цей чат.
msg-subscription-promocode-success =
    Промокод <code>{ $code }</code> прийнято.

    { $has_subscription ->
    [0] Знижка спрацює під час наступної покупки.
    *[1] { msg-subscription-new-success }
    }
msg-widget-card-caption = Картка не відкрилася? Оновіть Telegram.
plan-dedicated-ip-feature = 🌐 особистий IP (Швеція або Нідерланди)
