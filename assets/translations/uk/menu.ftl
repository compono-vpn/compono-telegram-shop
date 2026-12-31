count-days = { $n } { $n ->
    [one] день
    [few] дні
    *[many] днів
    }
count-hours = { $n } { $n ->
    [one] годину
    [few] години
    *[many] годин
    }
count-months = { $n } { $n ->
    [one] місяць
    [few] місяці
    *[many] місяців
    }
count-years = { $n } { $n ->
    [one] рік
    [few] роки
    *[many] років
    }
count-devices = { $n } { $n ->
    [one] пристрій
    [few] пристрої
    *[many] пристроїв
    }
count-devices-short = { $n } прист.
date = { $day } { $month ->
    [1] січня
    [2] лютого
    [3] березня
    [4] квітня
    [5] травня
    [6] червня
    [7] липня
    [8] серпня
    [9] вересня
    [10] жовтня
    [11] листопада
    *[12] грудня
    }
period-forever = Назавжди
for-forever = назавжди
for-month = на місяць
for-year = на рік
for-days = на { count-days }
for-months = на { count-months }
for-years = на { count-years }
plan-start = Старт
plan-pro = Про
plan-max = Макс
plan-ultra = Ультра
plan-quoted = «{ $plan }»
traffic-gb = { $amount } ГБ
traffic-tb = { $amount } ТБ
traffic-unlimited = безлімітний трафік
traffic-unlimited-short = безліміт
traffic-monthly = { $traffic } на місяць
devices-unlimited = без ліміту пристроїв
devices-unlimited-short = без ліміту
own-ip = свій IP
own-ip-long = особистий IP
price-free = безкоштовно
price-monthly = { $price } на місяць
with-discount = { $text }, знижка { $percent }%
card-trial-offer = Спробуйте VPN | { $time } | безкоштовно, { $limits }
card-trial-offer-free = Спробуйте VPN | Безкоштовно | { $limits }
card-month-offer = VPN на місяць | { $price } | { $limits }
card-month-offer-discount = VPN на місяць, знижка { $percent }% | { $price } | { $limits }
card-no-offer = VPN | Тарифи | на місяць, 3, 6 або рік
card-trial-over = Пробний період закінчився | { $price } | за місяць, { $limits }
card-trial-over-no-offer = Пробний період закінчився | Тарифи | на місяць, 3, 6 або рік
card-trial-traffic-over = Пробний трафік закінчився | { $price } | за місяць, { $limits }
card-trial-traffic-over-no-offer = Пробний трафік закінчився | Тарифи | на місяць, 3, 6 або рік
card-trial-unused = Пробний період | Ще { $time } | Натисніть «{ btn-menu-connect }»
card-trial-used = Пробний період | Ще { $time } | Сподобалося? Місяць за { $price }
card-trial-used-no-offer = Пробний період | Ще { $time } | { $limits }
card-paid = «{ $plan }» оплачено до { $date } | Ще { $time } | { $limits }
card-paid-unused = «{ $plan }» оплачено до { $date } | Ще { $time } | Натисніть «{ btn-menu-connect }»
card-paid-ending = Підписка закінчиться через | { $time } | Подовжте, дні не згорять
card-paid-endless = Тариф «{ $plan }» | Безстроковий | { $limits }
card-paid-over = Підписка «{ $plan }» | Закінчилася | Подовжте, щоб увімкнути VPN
card-paid-traffic-over = Трафік закінчився | 0 ГБ | залишилося із { $traffic }
card-disabled = Підписка | Вимкнена | Напишіть у підтримку
card-devices = Мої пристрої | { $used } з { $limit } |
card-devices-no-limit = Мої пристрої | { $used } | без ліміту пристроїв
card-invite = Знижка другу | { $percent }% | на першу оплату
card-invite-about = Запрошуйте друзів | Винагорода |
card-more = | Ще |
card-proxy = Проксі для | Telegram |
card-connect = Підключення | VPN |
card-subscription = | Підписка |
card-duration = Виберіть строк для тарифу | { $plan } | { $limits }
card-duration-discount = Виберіть строк, знижка { $percent }% | { $plan } | { $limits }
card-method = { $title } | { $price } | Виберіть спосіб оплати
card-crypto-asset = Виберіть монету й мережу | Крипта |
card-confirm = { $title } | { $price } | { $how }
card-paid-now = | Оплачено |
card-trial-on = Пробний період | Увімкнено | Залишилося підключити VPN
card-failed = | Не вдалося |
card-proxy-confirm = Проксі для Telegram | Pro | на { $time }
card-proxy-done = Проксі для Telegram | Готово |
card-promocode = | Промокод |
card-promocode-done = Промокод | Прийнято |
plans-note = Ціна за місяць
plans-note-empty = Тарифи
plans-note-discount = Ціна за місяць, знижку { $percent }% уже враховано
plans-note-discounts = Ціна за місяць, вашу знижку вже враховано
title-plan-period = «{ $plan }» { $period }
btn-offer-new = Купити за { $price }
btn-offer-month = Купити місяць за { $price }
language-name = Українська
btn-app-buy-from = Купити від { $price }
btn-app-buy = Купити
coin-network = { $coin }, мережа { $network }
change-note = Новий тариф увімкнеться одразу після оплати. Дні, що залишилися, збережуться.
change-note-endless = Новий тариф увімкнеться одразу після оплати й замінить ваш безстроковий.
date-with-year = { $date } { $year } року
change-note-now = { $plan } увімкнеться одразу після оплати й працюватиме до { $until }. Дні, що залишилися на { $old }, перерахуємо за ціною тарифів.
change-note-runs = { $plan } працює до { $until }, як і оплачено.
change-note-then = Потім увімкнеться { $next }, до { $end }.
card-language = Мова | Українська |
