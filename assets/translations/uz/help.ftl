btn-help-connect = 🔌 VPN ulanmayapti
btn-help-paid = 🧾 Toʻlov oʻtdi, lekin obuna yoʻq
btn-help-pay = 💳 Toʻlab boʻlmayapti
btn-help-link = 🔗 Havola ochilmayapti
btn-help-website = 🌍 Saytdagi xarid
btn-help-dedicated-ip = 🌐 Shaxsiy IP
btn-help-person = 👤 Operatorga yozish
btn-help-reply = ✍️ Javob yozish
btn-help-solved = ✅ Yordam berdi
btn-help-guide = 🚀 Qoʻllanmani ochish
btn-help-plans = 💳 Tarif tanlash
msg-help-main =
    <b>🛟 Yordam</b>

    Nima boʻlganini tanlang. Obunangiz, toʻlovingiz va serverlarni darhol tekshiraman.

    Boshqa savolingiz bormi yoki pulni qaytarib olmoqchimisiz? «Operatorga yozish» tugmasini bosing.
help-pay-not-applied = ⚠️ Toʻlov koʻrinyapti, lekin u obunani uzaytirganini tasdiqlab boʻlmadi. Qayta toʻlash shart emas. Operatorga yozing: men tekshirgan hamma narsa xabarda tayyor boʻladi.
help-pay-activating = ⏳ Toʻlov qabul qilindi, obuna yoqilmoqda. Odatda bu bir daqiqagacha vaqt oladi. Birozdan keyin shu boʻlimni qayta oching va ikkinchi marta toʻlamang.
help-pay-pending = ⏳ Toʻlov hisobi yaratilgan, lekin pul hali kelmagan. Agar allaqachon toʻlagan boʻlsangiz, bir necha daqiqa kuting, shu boʻlimni qayta oching va ikkinchi marta toʻlamang.
help-pay-pending-reason = { $plan_state ->
    [expired] Obunangiz { $plan_date }da tugagan.
    [limited] Tarifingizdagi trafik tugagan.
    *[other] Bu akkauntda hozircha faol obuna yoʻq.
    }
help-pay-unknown = Hozir toʻlovni tekshirib boʻlmadi. Agar allaqachon toʻlagan boʻlsangiz, ikkinchi marta toʻlamang. Bir necha daqiqa kuting yoki operatorga yozing.
help-plan-out-of-traffic = Obuna bor, lekin tarifdagi trafik tugagan, shuning uchun VPN ishlamayapti. Trafigi koʻproq tarifni tanlashingiz mumkin.
help-plan-works = ✅ «{ $plan_name }» obunasi { $plan_until } ishlaydi.
help-plan-refresh = Agar ilova eski muddatni koʻrsatsa, undagi obunani yangilang. Yordam bermadimi? Obunani ilovadan oʻchirib, qoʻllanma boʻyicha qaytadan qoʻshing.
msg-help-connect =
    <b>🔌 VPN ulanmayapti</b>

    { $plan_view ->
    [none] Bu akkauntda obuna yoʻq. VPN ishlashi uchun tarif tanlang. Agar saytda xarid qilgan boʻlsangiz, orqaga qaytib, «Saytdagi xarid» boʻlimini oching.
    [expired] Obunangiz { $plan_date }da tugagan, shuning uchun VPN ishlamayapti. Uni uzaytiring, hammasi yana ishlaydi.
    [limited] { help-plan-out-of-traffic }
    [disabled] Obunangiz hozir toʻxtatilgan. Operatorga yozing, sababini aniqlaymiz.
    [not_applied] { help-pay-not-applied }
    [activating] { help-pay-activating }
    [pending] { help-pay-pending-reason }

    { help-pay-pending }
    [unknown] { help-pay-unknown }
    *[active] ✅ Obuna { $plan_until } ishlaydi.
    }

    { $servers_state ->
    [all_down] ⚠️ Hozir serverlarimizda nosozlik bor. Ilovada hech narsani oʻzgartirish shart emas.
    [partly_down] ⚠️ Hozir nosozlik bor: { $servers_down }. Ilovada boshqa davlatni tanlang.
    [degraded] Hozir serverlarning bir qismi javob bermayapti. Bitta server ulanmasa, boshqasini tanlang.
    [up] ✅ Serverlar ishlayapti.
    *[unknown] Hozir serverlar holatini tekshirib boʻlmadi.
    }

    { $show_steps ->
    [0] { empty }
    *[1] Tartib bilan sinab koʻring:
    1. Ilovada obunani yangilang.
    2. Serverlar roʻyxatidan «Белый список» (Oq roʻyxat) serverini tanlang. U allaqachon tanlangan boʻlsa, «Direct»ni sinab koʻring: turli mobil operatorlarda turlicha ishlaydi.
    3. Boshqa davlatni tanlang.
    4. Boshqa VPNlarni oʻchiring va ilovani qayta ishga tushiring.
    }
msg-help-paid =
    <b>🧾 Toʻlov oʻtdi, lekin obuna yoʻq</b>

    { $payment_state ->
    [applied] ✅ Toʻlov qabul qilindi.
    [activating] { help-pay-activating }
    [pending] { help-pay-pending }
    [not_applied] { help-pay-not-applied }
    [ended] Oxirgi toʻlov qabul qilingan, lekin uning muddati tugagan. VPN yana ishlashi uchun obunani uzaytiring.
    [failed] Oxirgi toʻlov hisobi bekor qilingan yoki toʻlanmagan. Agar pul baribir yechilgan boʻlsa, ikkinchi marta toʻlamang, operatorga yozing va chekni ilova qiling.
    [refunded] Oxirgi toʻlov qaytarilgan, shuning uchun u obunani uzaytirmaydi. Agar bu xato boʻlsa, operatorga yozing.
    [none] { $has_paid_plan ->
        [1] Bot orqali qilingan toʻlov koʻrinmayapti, lekin obuna bor.
        *[0] Bu Telegram akkauntida toʻlov koʻrinmayapti. Agar saytda xarid qilgan boʻlsangiz, orqaga qaytib, «Saytdagi xarid» boʻlimini oching. Shu yerda toʻlagan boʻlsangiz, operatorga yozing va chekni ilova qiling.
    }
    *[unknown] { help-pay-unknown }
    }

    { $plan_note ->
    [works] { help-plan-works }

    { help-plan-refresh }
    [limited] { help-plan-out-of-traffic }
    *[no] { empty }
    }
msg-help-pay =
    <b>💳 Toʻlab boʻlmayapti</b>

    { $payment_state ->
    [not_applied] { help-pay-not-applied }
    [activating] { help-pay-activating }
    [pending] { help-pay-pending }

    Agar pul yechilmagan boʻlsa, «Yana», keyin «Obuna va promokod» boʻlimini oching, yangi toʻlov hisobi yarating va boshqa toʻlov usulini tanlang.
    [unknown] { help-pay-unknown }
    *[other] Agar pul yechilgan boʻlsa, ikkinchi marta toʻlamang, operatorga yozing.

    Yechilmagan boʻlsa, tartib bilan sinab koʻring:
    1. Yangi toʻlov hisobi yarating: eskisi 30 daqiqadan keyin bekor boʻladi.
    2. Ekranda boshqa toʻlov usuli boʻlsa, uni tanlang.
    3. Boshqa VPNni oʻchirib, urinib koʻring.

    Yana boʻlmadimi? Qanday xato chiqayotganini operatorga yozing.
    }
msg-help-link =
    <b>🔗 Havola ochilmayapti</b>

    { $plan_view ->
    [link] Mana obunangiz havolasi:

    <code>{ $url }</code>

    Nusxalash uchun ustiga bosing va VPN ilovasiga eskisining oʻrniga qoʻying. Uni hech kimga yubormang: u orqali obunangizdan foydalanish mumkin.
    [limited] { help-plan-out-of-traffic }
    [expired] Obunangiz { $plan_date }da tugagan, shuning uchun havola ishlamayapti. Obunani uzaytiring, havola yana ochiladi.
    [disabled] Obunangiz hozir toʻxtatilgan. Operatorga yozing, sababini aniqlaymiz.
    [not_applied] { help-pay-not-applied }
    [activating] { help-pay-activating }
    [pending] { help-pay-pending-reason }

    { help-pay-pending }
    [none] Bu akkauntda hozir obuna yoʻq, shuning uchun havola ham yoʻq. Tarif tanlang. Agar saytda xarid qilgan boʻlsangiz, orqaga qaytib, «Saytdagi xarid» boʻlimini oching.
    *[unknown] Hozir obunani tekshirib boʻlmadi. Operatorga yozing, qayta toʻlash shart emas.
    }
msg-help-website =
    <b>🌍 Saytdagi xarid</b>

    Saytdan olingan obuna Telegramsiz ham ishlaydi: ulanish havolasi toʻlovdan keyingi sahifada turadi.

    { $has_paid_plan ->
    [1] Bu akkauntda allaqachon «{ $plan_name }» obunasi bor, { $plan_until }. Agar bu oʻsha xaridingiz boʻlsa, hech narsani bogʻlash shart emas.
    *[0] { empty }
    }

    Obunani shu yerda koʻrish uchun oʻsha sahifada «Привязать Telegram» (Link Telegram) tugmasini bosing.

    Sahifa yopilib qolganmi? Operatorga yozing va xaridda koʻrsatgan elektron pochtangizni yuboring.
msg-help-dedicated-ip =
    <b>🌐 Shaxsiy IP</b>

    Bu internetdagi faqat sizga tegishli alohida manzil: boshqa mijozlar undan foydalanmaydi.

    { $is_ultra ->
    [1] U tarifingizga kiradi. Davlatni «Obuna va promokod» boʻlimidagi «Shaxsiy IP» tugmasi orqali tanlash mumkin. Uni 24 soat ichida ulaymiz va xabar yuboramiz.

    Keyin u serverlar roʻyxatida birinchi boʻlib chiqadi. Agar u yerda boʻlmasa, ilovada obunani yangilang.
    *[0] U «Ultra» tarifiga kiradi.
    }

    Ishlamayaptimi? Operatorga yozing.
msg-help-solved =
    <b>✅ Ajoyib!</b>

    Yana biror narsa kerak boʻlsa, yordam doim shu yerda.
msg-help-person =
    <b>👤 Bizga yozing</b>

    Nima boʻlganini shu chatning oʻzida yozing. Skrinshot yoki chekni ham yuborishingiz mumkin.

    Sizga operator javob beradi, javob shu yerga keladi.

help-support-write = Javobingizni shu chatning oʻzida yozing. Skrinshot yoki chekni ham yuborishingiz mumkin.
help-support-received = ✅ Xabar qabul qilindi. Javob shu yerga keladi. Yana biror narsa qoʻshmoqchimisiz? Shunchaki yozing.
help-support-unsupported = Bu yerga matn, rasm yoki 5 MB gacha PDF yuborish mumkin.
help-support-too-many = ⚠️ Bu xabar yuborilmadi: ketma-ket juda koʻp xabar yozildi. Keyinroq urinib koʻring.
help-support-failed = ⚠️ Xabar yuborilmadi. Qayta urinib koʻring yoki support@componovpn.com manziliga yozing.
help-support-reply = 💬 Qoʻllab-quvvatlash javobi

help-person-general = Assalomu alaykum! Menga yordam kerak.
help-person-topic =
    Assalomu alaykum! Menga yordam kerak: { $topic }.
    Obuna: { $plan }.
    { $extra }
help-topic-connect = VPN ulanmayapti
help-topic-paid = toʻlov oʻtdi, lekin obuna yoʻq
help-topic-pay = toʻlab boʻlmayapti
help-topic-link = havola ochilmayapti
help-topic-website = saytdagi xarid
help-topic-dedicated-ip = shaxsiy IP
help-topic-refund = pulni qaytarish
help-topic-points = ballarni yechib olish
help-topic-general = boshqa savol
help-until = { $date }gacha
help-until-unlimited = muddatsiz
help-plan-none = yoʻq
help-plan-trial = sinov, { $until }
help-plan-active = «{ $name }», { $until }
help-plan-expired = «{ $name }», { $date }da tugagan
help-plan-limited = «{ $name }», trafik tugagan
help-plan-disabled = «{ $name }», toʻxtatilgan
help-extra-payment = Oxirgi toʻlov: { $state ->
    [applied] qabul qilingan
    [pending] kutilmoqda
    [not_applied] qabul qilingan, lekin uzaytirish tasdiqlanmagan
    [activating] qabul qilingan, obuna yoqilmoqda
    [ended] qabul qilingan, muddati tugagan
    [failed] bekor qilingan yoki oʻtmagan
    [refunded] qaytarilgan
    [none] topilmadi
    *[unknown] tekshirib boʻlmadi
    }.
help-extra-servers = Serverlar: { $state ->
    [up] ishlayapti
    [degraded] bir qismi javob bermayapti
    [partly_down] ishlamayapti: { $down }
    [all_down] hammasida nosozlik
    *[unknown] tekshirib boʻlmadi
    }.
