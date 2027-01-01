msg-ruble-payments-note = <i>Рубльмен төлеу қазір қолжетімсіз. Рубльмен төлегіңіз келсе, «Қызметкерге жазу» түймесін басыңыз.</i>
msg-beta-tester-enrolled =
    🧪 <b>Дайын, сіз Compono бета-тестері болдыңыз!</b>

    Сізге жаңа протоколдар мен функцияларға, соның ішінде Hysteria2-ге ерте қолжетімділік аштық.

    Тізімде жаңа қосылымдар шығуы үшін VPN қосымшасында жазылым профилін жаңартыңыз.
msg-beta-tester-already-enrolled =
    🧪 <b>Сіз бета-тестілеу бағдарламасына қатысып жүрсіз.</b>

    Ерте қолжетімділік қосулы. Hysteria2 әлі көрінбесе, VPN қосымшасында жазылым профилін жаңартыңыз.
msg-beta-tester-ineligible =
    🧪 Бета-тестілеу белсенді ақылы жазылымы бар пайдаланушыларға қолжетімді.

    Жазылымды рәсімдеңіз немесе ұзартыңыз да, түймені қайта басыңыз.
msg-cancel-survey-other-prompt = ✍️ Не болғанын екі-үш сөзбен жазыңыз, біз оқимыз.
msg-cancel-survey-thanks = 🙏 Жауабыңызға рақмет! Ескереміз.
msg-cancel-survey-already-answered = Сіз жауап беріп қойғансыз, рақмет!
msg-tv-pair-confirm =
    📺 <b>Теледидарды VPN-ге қосасыз ба?</b>

    Код: <code>{ $code }</code>. Бұл код қазір теледидарыңыздың экранында тұрса ғана басыңыз.
msg-tv-pair-attached = ✅ Дайын. Теледидар қосылуды растауды сұрайды, оны пультпен растаңыз.
msg-tv-pair-no-subscription =
    📺 Теледидар үшін белсенді жазылым керек.

    Оны рәсімдеп, «Қосу» түймесін қайта басыңыз. <code>{ $code }</code> коды экранда шыққан сәттен бастап 10 минут жарамды.
msg-tv-pair-expired = ⌛ Код ескірді. Оны теледидарда жаңартып, қайта сканерлеңіз.
msg-tv-pair-used = Бұл код пайдаланылып қойған.
msg-tv-pair-rate-limited = Әрекет тым көп болды, бірнеше минут күтіңіз.
msg-tv-pair-failed = Теледидарды VPN-ге қосу мүмкін болмады. Қайталап көріңіз.
msg-tv-pair-cancelled = Бас тартылды. Теледидар VPN-ге қосылған жоқ.
msg-web-link-confirm =
    🔗 <b>Жазылымды осы Telegram-ға байланыстырасыз ба?</b>

    Ол ботта шығады: осы жерде құрылғы қосып, жазылымды ұзартып, еске салулар ала аласыз. Бұл сіздің сатып алғаныңыз болса ғана басыңыз.
msg-web-link-done = ✅ Дайын. Жазылым осы Telegram-ға байланыстырылды.
msg-web-link-not-found = ⌛ Сілтеме жарамады: ол ескірген немесе ондағы жазылым енді жұмыс істемейді. Қолдау қызметіне жазыңыз, көмектесеміз.
msg-web-link-used = Бұл жазылым басқа Telegram-ға байланыстырылған. Оны сіз жасамаған болсаңыз, қолдау қызметіне жазыңыз.
msg-web-link-active-subscription = Ботта белсенді жазылымыңыз бар, сондықтан екіншісін байланыстырмадық. Екеуі де жұмыс істей береді. Оларды біріктіру үшін қолдау қызметіне жазыңыз.
msg-web-link-email-unconfirmed = Бұл поштаға жазылым бұрын рәсімделген, сондықтан поштаның сіздікі екеніне көз жеткізуіміз керек. Қолдау қызметіне осы поштадан жазыңыз, сонда жазылымды байланыстырамыз. Сілтемеңіз бұрынғыдай жұмыс істейді.
msg-web-link-failed = Жазылымды байланыстыру мүмкін болмады. Қайталап көріңіз.
msg-web-link-cancelled = Бас тартылды. Жазылым байланыстырылған жоқ.
msg-recovery-offer-unavailable = Ұсыныс енді қолжетімсіз.
msg-recovery-offer-failed = Ұсынысты ашу мүмкін болмады. Қайталап көріңіз.
msg-source-survey-thanks = 🙏 Рақмет! Бұл бізге көмектеседі.
msg-source-survey-already-answered = Сіз жауап беріп қойғансыз, рақмет!
msg-dedicated-ip-not-ultra = Жеке IP «Ультра» тарифінде қолжетімді.
msg-dedicated-ip-already = Ел таңдалып қойған: { $country ->
    [LT] 🇱🇹 Литва
    [SE] 🇸🇪 Швеция
    *[NL] 🇳🇱 Нидерланд
}
msg-main-menu =
    { $status ->
    [LIMITED] { $reset_time ->
        [0] { empty }
        *[HAS] Трафиктің жаңаруына { $reset_time } қалды. Күткіңіз келмей ме? Трафигі көбірек тарифке ауысыңыз.
        }
    *[OTHER] { empty }
    }
msg-menu-devices =
    { $devices_empty ->
    [1] Әзірге бос. VPN қосыңыз, сонда құрылғы осында шығады.
    *[0] Құрылғыны ажырату үшін жанындағы ❌ белгісін басыңыз. Көбірек құрылғы керек пе? Тарифті ауыстырыңыз.
    }
msg-menu-connect = Нұсқаулықта бәрі қадам-қадаммен жазылған. VPN қосымшаңыз бар болса, тек сілтемені алыңыз.
msg-menu-connect-more = «QR-код» түймесін басып, басқа құрылғының камерасын кодқа бағыттаңыз. Ол құрылғыда VPN қосымшасы бар болса, тек сілтемені алыңыз.
msg-menu-connect-qr = Басқа құрылғының камерасын кодқа бағыттаңыз. Оны ешкімге жібермеңіз: ол арқылы жазылымыңызды пайдалануға болады.
msg-menu-connect-link =
    Қосылу сілтемеңіз:

    <code>{ $url }</code>

    Оны көшіріп, VPN қосымшасына, мысалы Hiddify немесе v2rayNG-ге қойыңыз. Ешкімге жібермеңіз: ол арқылы жазылымыңызды басқа біреу пайдалана алады.
msg-menu-info = { frg-user }
msg-menu-invite =
    Досыңызға өз сілтемеңізді жіберіңіз. Ол 3 айға немесе бір жылға төлесе, сіз <b>{ $long_reward_amount } күндік VPN</b> аласыз. Өз жазылымыңыз болмаса да шақыра аласыз.

    Сілтемемен келгендер: { $referrals }
    Төлегендер: { $payments }
    { $reward_type ->
    [POINTS] Балдарыңыз: { $points }
    *[EXTRA_DAYS] { empty }
    }
msg-menu-invite-about =
    <b>🎁 Сыйақы туралы толығырақ</b>

    <b>✨ Сыйақыны қалай алуға болады:</b>
    <blockquote>
    { $accrual_strategy ->
    [ON_FIRST_PAYMENT] Сыйақы шақырылған пайдаланушы жазылымды алғаш сатып алғанда беріледі.
    [ON_EACH_PAYMENT] Сыйақы шақырылған пайдаланушы жазылымды сатып алған не ұзартқан сайын беріледі.
    *[OTHER] { $accrual_strategy }
    }
    </blockquote>

    <b>🎟 Досыңыз не алады:</b>
    <blockquote>
    Сіздің сілтемеңізбен алғашқы төлемге <b>{ $invitee_discount }%</b> жеңілдік.
    </blockquote>

    <b>💎 Сіз не аласыз:</b>
    <blockquote>
    Сыйақы өз жазылымыңыз болмаса да беріледі, ондай жағдайда жаңа жазылым ашамыз.

    { $max_level ->
    [1] Шақырылған достарыңыз үшін: { $reward_level_1 }
    *[MORE]
    { $identical_reward ->
    [0]
    1️⃣ Достарыңыз үшін: { $reward_level_1 }
    2️⃣ Достарыңыз шақырғандар үшін: { $reward_level_2 }
    *[1]
    Достарыңыз және олар шақырғандар үшін: { $reward_level_1 }
    }
    }
    Досыңыз <b>{ $long_reward_min_days }+ күндік</b> тарифті төлесе, сіз <b>{ $long_reward_amount } күндік</b> VPN аласыз.

    { $reward_strategy_type ->
    [AMOUNT] { $reward_type ->
        [POINTS] { space }
        [EXTRA_DAYS] <i>(Барлық қосымша күн қазіргі жазылымыңызға қосылады)</i>
        *[OTHER] { $reward_type }
    }
    [PERCENT] { $reward_type ->
        [POINTS] <i>(Балл олар сатып алған жазылым құнынан пайызбен есептеледі)</i>
        [EXTRA_DAYS] <i>(Қосымша күн олар сатып алған жазылымнан пайызбен есептеледі)</i>
        *[OTHER] { $reward_type }
    }
    *[OTHER] { $reward_strategy_type }
    }
    </blockquote>
msg-invite-reward = { $value }{ $reward_strategy_type ->
    [AMOUNT] { $reward_type ->
        [POINTS] { space }балл
        [EXTRA_DAYS] { space }қосымша күн
        *[OTHER] { $reward_type }
    }
    [PERCENT] % { $reward_type ->
        [POINTS] балл
        [EXTRA_DAYS] қосымша күн
        *[OTHER] { $reward_type }
    }
    *[OTHER] { $reward_strategy_type }
    }
msg-subscription-new-success = Енді VPN қосу ғана қалды. Төмендегі түймені басыңыз, нұсқаулық ашылады.
msg-subscription-renew-success = Жазылым ұзартылды, қосылған мерзім: { $added_duration }.
msg-subscription-crypto-asset = <i>1 USDC немесе 1 USDT = 1 $.</i>
msg-subscription-confirm =
    { $crypto_asset ->
    [0] { empty }
    *[HAS] <b>Төлем валютасы</b>: { $crypto_asset }

    <i>Төлем бетінде көрсетілген соманы дәл сол күйінде және сол желіде жіберіңіз. Төлем беті жасалған соң бір сағаттан кейін жабылады.</i>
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
msg-subscription-trial = Төмендегі түймені басыңыз, нұсқаулық ашылады.
msg-subscription-success =
    { $purchase_type ->
    [NEW] { msg-subscription-new-success }
    [RENEW] { msg-subscription-renew-success }
    [CHANGE] { msg-subscription-change-success }
    *[OTHER] { $purchase_type }
    }
msg-subscription-change-success = Дайын, енді тарифіңіз «{ $plan_name }».
msg-proxy-confirm =
    <b>⭐ 30 күндік Pro-прокси</b>
    { $stars_only ->
    [1] <b>{ $price }</b>, Telegram жұлдыздарымен төленеді.
    *[0] <b>{ $price }</b>.
    }

    Төлемнен кейін қосу түймесі осында шығады.

    { $stars_only ->
    [1] { msg-ruble-payments-note }
    *[0] { empty }
    }
msg-subscription-failed = Қате туралы біліп отырмыз. Бірер минуттан кейін қайталап көріңіз немесе қолдау қызметіне жазыңыз.
msg-subscription-promocode = Промокодты осы чатқа жазыңыз.
msg-subscription-promocode-success =
    <code>{ $code }</code> промокоды қабылданды.

    { $has_subscription ->
    [0] Жеңілдік келесі сатып алғанда қолданылады.
    *[1] { msg-subscription-new-success }
    }
msg-widget-card-caption = Карточка ашылмады ма? Telegram-ды жаңартыңыз.
plan-dedicated-ip-feature = 🌐 жеке IP (Швеция немесе Нидерланд)
