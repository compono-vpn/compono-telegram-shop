ntf-menu-refreshed = <i>Menyu yangilandi</i>
ntf-error-lost-context = <i>⚠️ Xato yuz berdi. Suhbat qayta boshlandi.</i>
ntf-event-cancel-survey-prompt =
    <b>😕 Toʻlov oʻtmadi</b>

    Nima xalaqit berdi? Bir marta bosib javob bering, biz buni tuzatamiz.
ntf-source-survey-prompt =
    <b>Biz haqimizda qayerdan bildingiz?</b>

    Bir marta bosib javob bering, shunda Compono haqida qayerda aytish kerakligini bilib olamiz.
ntf-dedicated-ip-offer = 🎉 Ultra tarifi yoqildi! Shaxsiy IP uchun davlatni tanlang:
ntf-dedicated-ip-pick = 🌐 Shaxsiy IP uchun davlatni tanlang:
ntf-dedicated-ip-accepted = Qabul qilindi! Shaxsiy IP manzilingizni 24 soat ichida ulaymiz va u ishlay boshlaganda xabar yuboramiz.
ntf-dedicated-ip-current =
    🌐 <b>Shaxsiy IP:</b> { $country ->
        [LT] 🇱🇹 Litva
        [SE] 🇸🇪 Shvetsiya
        *[NL] 🇳🇱 Niderlandiya
    }

    U istalgan VPN ilovasida «{ $country ->
        [LT] 🇱🇹 Lithuania
        [SE] 🇸🇪 Sweden
        *[NL] 🇳🇱 Netherlands
    } · Выделенный IP» (Shaxsiy IP) serverida ishlaydi: u serverlar roʻyxatida birinchi turadi. Agar u yerda boʻlmasa, ilovada obunani yangilang. IP ulangani haqida hali yozmagan boʻlsak, demak, ulayapmiz: bu 24 soatgacha vaqt oladi.
ntf-event-user-not-connected =
    <b>👋 Ulanishda yordam kerakmi?</b>

    Hali VPNga ulanmaganingizni koʻrdik. Bu bir necha daqiqa vaqt oladi: quyidagi tugmani bosing, sizga barcha bosqichlarda yoʻl koʻrsatamiz.

    Savollaringiz boʻlsa, qoʻllab-quvvatlashga yozing, biz doim aloqadamiz!
ntf-event-setup-reminder-24h =
    <b>👋 VPN hali ulanmagan</b>

    Siz sinov davrini yoqdingiz, lekin hali ulanmadingiz. Bu tez: ulanish sahifasini oching va uchta bosqichni bajaring.

    Boʻlmayaptimi? Qoʻllab-quvvatlashga yozing, yordam beramiz.
ntf-event-setup-checkin =
    <b>Ulandimi?</b>

    Siz VPNni sozlashni boshlagan edingiz. Uni yoqa oldingizmi?
ntf-setup-checkin-connected =
    <b>Ajoyib, hammasi ishlayotganidan xursandmiz! 🎉</b>

    Sinov davri yaqinda tugaydi. VPN uzilib qolmasligi uchun 30 kunlik obuna sotib oling.
ntf-setup-checkin-not-connected =
    <b>Keling, birga hal qilamiz</b>

    Tartib bilan sinab koʻring:
    1. Serverlar roʻyxatida «Белый список» (Oq roʻyxat) va «Direct» serverlarini almashtirib koʻring: turli mobil operatorlarda turlicha ishlaydi.
    2. Ilovada obunani yangilang.
    3. Boshqa ilovani sinab koʻring, havolalar ulanish sahifasida bor.

    Yordam bermadimi? Qoʻllab-quvvatlashga yozing, biz aloqadamiz.
ntf-event-user-expiring =
    { $is_trial ->
    [0]
    <b>⚠️ Diqqat! Obunangiz tugashiga { unit-day } qoldi.</b>

    Xizmatdan uzilib qolmaslik uchun uni oldindan uzaytiring!
    *[1]
    <b>⚠️ Diqqat! Sinov davringiz tugashiga { unit-day } qoldi.</b>

    Xizmatdan uzilib qolmaslik uchun obuna sotib oling!
    }
ntf-event-user-expired =
    <b>⛔ Diqqat! Xizmatdan foydalanish toʻxtatildi, VPN ishlamayapti.</b>

    { $is_trial ->
    [0] Obunangiz tugadi, VPNdan foydalanishda davom etish uchun uni uzaytiring!
    *[1]
    Bepul sinov davringiz tugadi. Xizmatdan foydalanishda davom etish uchun obuna sotib oling!
    }
ntf-event-user-expired-offer =
    <b>⛔ Sinov davri tugadi, VPN ishlamayapti.</b>

    🎁 Obunaning birinchi oyiga 30% chegirma beramiz. Taklif bir martalik, keyin narx odatdagidek.
ntf-event-user-expired-ago =
    <b>⛔ Diqqat! Xizmatdan foydalanish toʻxtatildi, VPN ishlamayapti.</b>

    { $is_trial ->
    [0] Obunangiz { unit-day } oldin tugadi, xizmatdan foydalanishda davom etish uchun uni uzaytiring!
    *[1] Bepul sinov davringiz { unit-day } oldin tugadi. Xizmatdan foydalanishda davom etish uchun obuna sotib oling!
    }
ntf-event-user-limited =
    <b>⛔ Diqqat! Xizmatdan foydalanish toʻxtatildi, VPN ishlamayapti.</b>

    Trafigingiz tugadi. { $is_trial ->
    [0] { $traffic_strategy ->
        [NO_RESET] Trafikni yangilash va xizmatdan foydalanishda davom etish uchun obunani uzaytiring!
        *[RESET] Trafik { $reset_time }dan keyin tiklanadi. Trafikni yangilash uchun obunani uzaytirishingiz ham mumkin.
        }
    *[1] { $traffic_strategy ->
        [NO_RESET] Xizmatdan foydalanishda davom etish uchun obuna sotib oling!
        *[RESET] Trafik { $reset_time }dan keyin tiklanadi. Xizmatdan cheklovsiz foydalanish uchun obuna sotib olishingiz ham mumkin.
        }
    }
ntf-event-user-referral-attached =
    <b>🎉 Siz doʻstingizni taklif qildingiz!</b>

    <blockquote>
    Foydalanuvchi <b>{ $name }</b> taklif havolangiz orqali qoʻshildi! Agar u 3 oy yoki bir yil uchun toʻlasa, siz kattaroq mukofot olasiz.
    </blockquote>
ntf-event-user-referral-invitee-reward =
    <b>🎁 Sizga taklif boʻyicha chegirma bor!</b>

    <blockquote>
    Birinchi toʻlovda <b>{ $discount }%</b> chegirma avtomatik qoʻllanadi.
    </blockquote>
ntf-event-user-loyalty-reward =
    <b>Boshidanoq Compono VPN bilan birga boʻlganingiz uchun rahmat.</b>

    <blockquote>
    Faol obunangizga <b>{ $days } kun</b> qoʻshdik va keyingi toʻlovlaringiz uchun
    <b>{ $discount }% shaxsiy chegirma</b> biriktirdik.
    </blockquote>
ntf-event-user-referral-reward =
    <b>💰 Sizga mukofot berildi!</b>

    <blockquote>
    Foydalanuvchi <b>{ $name }</b> toʻlov qildi. Obunangizga <b>{ $value } { $reward_type ->
    [POINTS] ball
    [EXTRA_DAYS] qoʻshimcha kun
    *[OTHER] { $reward_type }
    }</b> qoʻshildi!
    </blockquote>
ntf-event-user-referral-reward-subscription =
    <b>🎉 Taklif uchun sizga obuna ochildi!</b>

    <blockquote>
    Foydalanuvchi <b>{ $name }</b> toʻlov qildi va biz sizga <b>{ $value } kunlik</b> obuna berdik. Buning uchun oʻz obunangiz boʻlishi shart emas.
    </blockquote>

    <i>Ulanish uchun quyidagi tugmani bosing.</i>
ntf-event-user-referral-reward-banked =
    <b>💰 Kutib turgan mukofotingiz berildi!</b>

    <blockquote>
    Endi sizda faol obuna bor, shuning uchun unga avval taklif uchun yigʻilgan mukofotdan <b>{ $value } qoʻshimcha kun</b> qoʻshdik!
    </blockquote>
ntf-command-paysupport = 💸 <b>Pulni qaytarishni soʻrash uchun qoʻllab-quvvatlashga yozing.</b>
ntf-command-help = 🆘 <b>Qoʻllab-quvvatlash bilan bogʻlanish uchun quyidagi tugmani bosing. Muammoingizni hal qilishga yordam beramiz.</b>
ntf-channel-join-required = ❇️ Kanalimizga obuna boʻling va <b>bepul kunlar, aksiyalar va yangiliklar</b> oling! Obuna boʻlgach, «Tasdiqlash» tugmasini bosing.
ntf-channel-join-required-left = ⚠️ Siz kanalimizdan chiqib ketdingiz! Botdan foydalanish uchun kanalga obuna boʻling.
ntf-channel-incentive = ❇️ Kanalimizga obuna boʻling va VPN toʻloviga qoʻshimcha <b>{ $percent }%</b> chegirma oling. Kanalga obuna boʻlib turganingizda chegirma avtomatik qoʻllanadi.
ntf-rules-accept-required = ⚠️ <b>Xizmatdan foydalanishdan oldin, iltimos, xizmatning <a href="{ $url }">Foydalanish shartlari</a> bilan tanishib chiqing va ularni qabul qiling.</b>
ntf-channel-join-error = <i>⚠️ Kanalga obunangiz koʻrinmayapti. Obuna boʻlganingizni tekshirib, qayta urinib koʻring.</i>
ntf-throttling-many-requests = <i>⚠️ Juda koʻp soʻrov yuboryapsiz, iltimos, biroz kuting.</i>
ntf-invite-withdraw-points-error = ❌ Almashtirish uchun ballaringiz yetarli emas.
ntf-access-denied = <i>🚧 Botda texnik ishlar ketyapti, keyinroq urinib koʻring.</i>
ntf-access-denied-registration = <i>❌ Yangi foydalanuvchilarni roʻyxatdan oʻtkazish toʻxtatilgan.</i>
ntf-access-denied-only-invited = <i>❌ Yangi foydalanuvchilar faqat boshqa foydalanuvchining taklifi bilan roʻyxatdan oʻta oladi.</i>
ntf-access-denied-purchasing = <i>🚧 Botda texnik ishlar ketyapti, bot yana ishga tushganda sizga xabar keladi.</i>
ntf-access-allowed = <i>❇️ Botning barcha imkoniyatlari yana ishlayapti, kutganingiz uchun rahmat.</i>
ntf-subscription-plans-not-available = <i>❌ Mavjud tariflar yoʻq.</i>
ntf-subscription-gateways-not-available = <i>❌ Mavjud toʻlov usullari yoʻq.</i>
ntf-subscription-renew-plan-unavailable = <i>❌ Tarifingiz eskirgan, uni uzaytirib boʻlmaydi.</i>
ntf-subscription-payment-creation-failed = <i>❌ Toʻlovni yaratishda xato yuz berdi, keyinroq urinib koʻring.</i>
ntf-proxy-already-included = <i>🎁 Shaxsiy proksi Compono VPN obunangizga allaqachon kiradi, uni sotib olish shart emas.</i>
ntf-trial-auto-assigned =
    <b>✅ Sinov obunasi muvaffaqiyatli olindi!</b>

    Xizmatimizdan foydalanishni boshlash uchun quyidagi tugmani bosing va koʻrsatmalarga amal qiling!
ntf-trial-unavailable = <i>❌ Sinov obunasi vaqtincha mavjud emas.</i>
ntf-trial-already-used = <i>❌ Siz sinov obunasidan allaqachon foydalangansiz.</i>
ntf-promocode-not-found = <i>❌ Promokod topilmadi.</i>
ntf-promocode-activated = <i>✅ <code>{ $code }</code> promokodi muvaffaqiyatli faollashtirildi!</i>
ntf-promocode-inactive = <i>❌ Promokod faol emas.</i>
ntf-promocode-expired = <i>❌ Promokod muddati tugagan.</i>
ntf-promocode-depleted = <i>❌ Promokoddan foydalanish limiti tugagan.</i>
ntf-promocode-already-activated = <i>❌ Siz bu promokodni allaqachon faollashtirgansiz.</i>
ntf-promocode-not-available = <i>❌ Bu promokod siz uchun mavjud emas.</i>
ntf-promocode-type-not-supported = <i>❌ Bu turdagi mukofot hozircha qoʻllab-quvvatlanmaydi.</i>
ntf-promocode-no-subscription = <i>❌ Promokodni qoʻllash uchun faol obuna kerak.</i>
ntf-promocode-already-has-subscription = <i>❌ Sizda allaqachon faol obuna bor.</i>
ntf-promocode-activation-failed = <i>❌ Promokodni faollashtirib boʻlmadi. Keyinroq urinib koʻring.</i>
ntf-payment-nudge =
    <b>Toʻlov yakunlanmadi</b>

    { $stars ->
    [1] «{ $plan }» buyurtmangiz ({ $price }) hali sizni kutyapti. Telegram Stars bilan toʻlash uchun quyidagi tugmani bosing.
    *[0] «{ $plan }» buyurtmangiz ({ $price }) hali sizni kutyapti. Oʻsha toʻlovga qayting yoki boshqa usulni tanlang: bank sahifasi qotib qolgan boʻlsa, odatda boshqa usul yordam beradi.
    }
ntf-crypto-underpaid =
    <b>⏳ Summa toʻliq kelmadi</b>

    { $expected } { $token } oʻrniga { $received } { $token } keldi, { $missing } { $token } yetishmayapti.

    Oʻsha toʻlov sahifasini oching va qolganini { $network } tarmogʻida yuboring. Summa toʻliq kelganda obuna oʻzi yoqiladi.
ntf-crypto-expired =
    <b>⌛ Toʻlov vaqti tugadi</b>

    { $expected } { $token } oʻtkazmasi kelmadi, obuna oʻzgarmadi.

    Agar summani toʻliq yuborgan boʻlsangiz, hech narsa qilmang: u yetib kelganda hisobga olinadi. Yubormagan boʻlsangiz, toʻlovni qaytadan boshlang.
ntf-crypto-expired-underpaid =
    <b>⚠️ Toʻlov yopildi, summa toʻliq kelmadi</b>

    { $expected } { $token } oʻrniga { $received } { $token } keldi, obuna yoqilmadi.

    Bizga yozing, bu toʻlov boʻyicha masalani hal qilamiz.
ntf-crypto-needs-review =
    <b>🔎 Toʻlov qabul qilindi, lekin tarif oʻzgarmadi</b>

    { $expected } $ miqdoridagi toʻlov kelganda sizda allaqachon boshqa tarif bor edi. Biz hech narsani oʻzgartirmadik va toʻlovni qoʻlda tekshiramiz.

    Sizga qaysi tarif kerakligini bizga yozing.
ntf-recovery-offer =
    <b>🎁 Birinchi oyga 30% chegirma</b>

    Toʻlov oʻtmadi, bunday ham boʻladi. Birinchi oyga 30% chegirma beramiz: { $stars_only ->
    [1] tugmani bosing, tarifni tanlang va Telegram Stars bilan toʻlang.
    *[0] tugmani bosing va toʻlov usulini tanlang.
    } Taklif bir martalik, keyin narx odatdagidek.
