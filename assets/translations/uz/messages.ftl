msg-ruble-payments-note = <i>Hozir rublda toʻlab boʻlmaydi. Rublda toʻlamoqchi boʻlsangiz, «Operatorga yozish»ni bosing.</i>
msg-beta-tester-enrolled =
    🧪 <b>Tayyor, siz Compono beta-testeri boʻldingiz!</b>

    Sizga yangi protokollar va funksiyalardan, jumladan Hysteria2 dan erta foydalanish imkonini ochdik.

    Yangi ulanishlar roʻyxatda paydo boʻlishi uchun VPN ilovasida obuna profilini yangilang.
msg-beta-tester-already-enrolled =
    🧪 <b>Siz allaqachon beta-test dasturida qatnashyapsiz.</b>

    Erta foydalanish yoqilgan. Hysteria2 hali koʻrinmasa, VPN ilovasida obuna profilini yangilang.
msg-beta-tester-ineligible =
    🧪 Beta-test faol pullik obunasi bor foydalanuvchilar uchun ochiq.

    Obuna sotib oling yoki uni uzaytiring va tugmani yana bir marta bosing.
msg-cancel-survey-other-prompt = ✍️ Nima boʻlganini ikki ogʻiz yozib yuboring, oʻqib chiqamiz.
msg-cancel-survey-thanks = 🙏 Javobingiz uchun rahmat! Buni hisobga olamiz.
msg-cancel-survey-already-answered = Siz allaqachon javob bergansiz, rahmat!
msg-tv-pair-confirm =
    📺 <b>Televizor ulansinmi?</b>

    Kod: <code>{ $code }</code>. Faqat shu kod hozir televizoringiz ekranida turgan boʻlsa bosing.
msg-tv-pair-attached = ✅ Tayyor. Televizor ulanishni tasdiqlashni soʻraydi, uni pult bilan tasdiqlang.
msg-tv-pair-no-subscription =
    📺 Televizor uchun faol obuna kerak.

    Obuna sotib oling va «Ulash» tugmasini yana bir marta bosing. <code>{ $code }</code> kodi ekranda paydo boʻlganidan boshlab 10 daqiqa amal qiladi.
msg-tv-pair-expired = ⌛ Kod eskirgan. Uni televizorda yangilab, qayta skanerlang.
msg-tv-pair-used = Bu koddan allaqachon foydalanilgan.
msg-tv-pair-rate-limited = Urinishlar juda koʻp, bir necha daqiqa kuting.
msg-tv-pair-failed = Televizorni ulab boʻlmadi. Qayta urinib koʻring.
msg-tv-pair-cancelled = Bekor qilindi. Televizor ulanmadi.
msg-web-link-confirm =
    🔗 <b>Obuna shu Telegramga bogʻlansinmi?</b>

    U botda paydo boʻladi: shu yerda qurilmalarni ulash, obunani uzaytirish va eslatmalar olish mumkin boʻladi. Faqat bu sizning xaridingiz boʻlsa bosing.
msg-web-link-done = ✅ Tayyor. Obuna shu Telegramga bogʻlandi.
msg-web-link-not-found = ⌛ Havola ishlamadi: u eskirgan yoki undagi obuna endi amal qilmaydi. Qoʻllab-quvvatlashga yozing, yordam beramiz.
msg-web-link-used = Bu obuna allaqachon boshqa Telegramga bogʻlangan. Agar buni siz qilmagan boʻlsangiz, qoʻllab-quvvatlashga yozing.
msg-web-link-active-subscription = Botda allaqachon faol obunangiz bor, shuning uchun ikkinchisini bogʻlamadik. Ikkalasi ham ishlayveradi. Ularni birlashtirish uchun qoʻllab-quvvatlashga yozing.
msg-web-link-email-unconfirmed = Bu pochtaga obuna avvalroq rasmiylashtirilgan, shuning uchun pochta sizniki ekanini tekshirishimiz kerak. Shu pochtadan qoʻllab-quvvatlashga yozing, obunani bogʻlab beramiz. Havolangiz avvalgidek ishlayveradi.
msg-web-link-failed = Obunani bogʻlab boʻlmadi. Qayta urinib koʻring.
msg-web-link-cancelled = Bekor qilindi. Obuna bogʻlanmadi.
msg-recovery-offer-unavailable = Taklif endi amal qilmaydi.
msg-recovery-offer-failed = Taklifni ochib boʻlmadi. Qayta urinib koʻring.
msg-source-survey-thanks = 🙏 Rahmat! Bu bizga yordam beradi.
msg-source-survey-already-answered = Siz allaqachon javob bergansiz, rahmat!
msg-dedicated-ip-not-ultra = Shaxsiy IP «Ultra» tarifida mavjud.
msg-dedicated-ip-already = Davlat allaqachon tanlangan: { $country ->
    [LT] 🇱🇹 Litva
    [SE] 🇸🇪 Shvetsiya
    *[NL] 🇳🇱 Niderlandiya
}
msg-main-menu =
    { $status ->
    [LIMITED] { $reset_time ->
        [0] { empty }
        *[HAS] Trafik { $reset_time }dan keyin yangilanadi. Kutishni xohlamaysizmi? Kattaroq tarifga oʻting.
        }
    *[OTHER] { empty }
    }
msg-menu-devices =
    { $devices_empty ->
    [1] Hozircha boʻsh. VPNni ulang, qurilma shu yerda paydo boʻladi.
    *[0] Qurilmani uzish uchun yonidagi ❌ tugmasini bosing. Koʻproq qurilma kerakmi? Tarifni almashtiring.
    }
msg-menu-connect = Qoʻllanmada hammasi bosqichma-bosqich koʻrsatilgan. VPN ilovangiz allaqachon boʻlsa, faqat havolani oling.
msg-menu-connect-more = «QR-kod» tugmasini bosing va boshqa qurilma kamerasini kodga qarating. Agar u yerda VPN ilovasi boʻlsa, faqat havolani oling.
msg-menu-connect-qr = Boshqa qurilma kamerasini kodga qarating. Uni hech kimga yubormang: u orqali obunangizdan foydalanish mumkin.
msg-menu-connect-link =
    Ulanish havolangiz:

    <code>{ $url }</code>

    Uni nusxalab, VPN ilovasiga qoʻying, masalan, Hiddify yoki v2rayNG ga. Uni hech kimga yubormang: u orqali obunangizdan foydalanish mumkin.
msg-menu-info = { frg-user }
msg-menu-invite =
    Doʻstingizga oʻz havolangizni yuboring. Agar u 3 oy yoki bir yil uchun toʻlasa, siz <b>{ $long_reward_amount } kunlik VPN</b> olasiz. Oʻzingizda obuna boʻlmasa ham taklif qilishingiz mumkin.

    Havola orqali kelganlar: { $referrals }
    Toʻlaganlar: { $payments }
    { $reward_type ->
    [POINTS] Ballaringiz: { $points }
    *[EXTRA_DAYS] { empty }
    }
msg-menu-invite-about =
    <b>🎁 Mukofot haqida batafsil</b>

    <b>✨ Mukofotni qanday olish mumkin:</b>
    <blockquote>
    { $accrual_strategy ->
    [ON_FIRST_PAYMENT] Mukofot taklif qilingan foydalanuvchi obunani birinchi marta sotib olganda beriladi.
    [ON_EACH_PAYMENT] Mukofot taklif qilingan foydalanuvchi obunani har safar sotib olganda yoki uzaytirganda beriladi.
    *[OTHER] { $accrual_strategy }
    }
    </blockquote>

    <b>🎟 Doʻstingiz nima oladi:</b>
    <blockquote>
    Havolangiz orqali birinchi toʻlovga <b>{ $invitee_discount }%</b> chegirma.
    </blockquote>

    <b>💎 Siz nima olasiz:</b>
    <blockquote>
    Oʻzingizda obuna boʻlmasa ham mukofot beriladi: bunday holda sizga yangi obuna ochamiz.

    { $max_level ->
    [1] Taklif qilingan doʻstlar uchun: { $reward_level_1 }
    *[MORE]
    { $identical_reward ->
    [0]
    1️⃣ Doʻstlaringiz uchun: { $reward_level_1 }
    2️⃣ Doʻstlaringiz taklif qilganlar uchun: { $reward_level_2 }
    *[1]
    Doʻstlaringiz va ular taklif qilganlar uchun: { $reward_level_1 }
    }
    }
    Agar doʻstingiz <b>{ $long_reward_min_days }+ kunlik</b> tarif uchun toʻlasa, siz <b>{ $long_reward_amount } kunlik</b> VPN olasiz.

    { $reward_strategy_type ->
    [AMOUNT] { $reward_type ->
        [POINTS] { space }
        [EXTRA_DAYS] <i>(Barcha qoʻshimcha kunlar joriy obunangizga qoʻshiladi)</i>
        *[OTHER] { $reward_type }
    }
    [PERCENT] { $reward_type ->
        [POINTS] <i>(Ular sotib olgan obuna narxidan foiz hisobida ball)</i>
        [EXTRA_DAYS] <i>(Ular sotib olgan obunadan foiz hisobida qoʻshimcha kunlar)</i>
        *[OTHER] { $reward_type }
    }
    *[OTHER] { $reward_strategy_type }
    }
    </blockquote>
msg-invite-reward = { $value }{ $reward_strategy_type ->
    [AMOUNT] { $reward_type ->
        [POINTS] { space }ball
        [EXTRA_DAYS] { space }qoʻshimcha kun
        *[OTHER] { $reward_type }
    }
    [PERCENT] % { $reward_type ->
        [POINTS] ball
        [EXTRA_DAYS] qoʻshimcha kun
        *[OTHER] { $reward_type }
    }
    *[OTHER] { $reward_strategy_type }
    }
msg-subscription-new-success = Endi VPNni ulash qoldi. Quyidagi tugmani bosing, qoʻllanma ochiladi.
msg-subscription-renew-success = Obuna { $added_duration }ga uzaytirildi.
msg-subscription-crypto-asset = <i>1 USDC yoki 1 USDT = 1 $.</i>
msg-subscription-confirm =
    { $crypto_asset ->
    [0] { empty }
    *[HAS] <b>Toʻlov valyutasi</b>: { $crypto_asset }

    <i>Toʻlov sahifasida koʻrsatilgan summaning aynan oʻzini oʻsha tarmoqda yuboring. Toʻlov sahifasi yaratilganidan bir soat oʻtib yopiladi.</i>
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
msg-subscription-trial = Quyidagi tugmani bosing, qoʻllanma ochiladi.
msg-subscription-success =
    { $purchase_type ->
    [NEW] { msg-subscription-new-success }
    [RENEW] { msg-subscription-renew-success }
    [CHANGE] { msg-subscription-change-success }
    *[OTHER] { $purchase_type }
    }
msg-subscription-change-success = Tayyor, endi tarifingiz «{ $plan_name }».
msg-proxy-confirm =
    <b>⭐ 30 kunlik Pro proksi</b>
    { $stars_only ->
    [1] <b>{ $price }</b>, Telegram Stars bilan toʻlanadi.
    *[0] <b>{ $price }</b>.
    }

    Toʻlovdan keyin ulash tugmasi shu yerda paydo boʻladi.

    { $stars_only ->
    [1] { msg-ruble-payments-note }
    *[0] { empty }
    }
msg-subscription-failed = Xato haqida allaqachon bilamiz. Bir necha daqiqadan keyin qayta urinib koʻring yoki qoʻllab-quvvatlashga yozing.
msg-subscription-promocode = Promokodni shu chatga yozing.
msg-subscription-promocode-success =
    <code>{ $code }</code> promokodi qabul qilindi.

    { $has_subscription ->
    [0] Chegirma keyingi xaridda ishlaydi.
    *[1] { msg-subscription-new-success }
    }
msg-widget-card-caption = Kartochka ochilmadimi? Telegramni yangilang.
plan-dedicated-ip-feature = 🌐 shaxsiy IP (Shvetsiya yoki Niderlandiya)
