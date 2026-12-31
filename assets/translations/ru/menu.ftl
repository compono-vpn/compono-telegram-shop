# Words of the start screen, banners, plans and payment. Read by src/core/i18n/texts.py.
# A "card-" text is one banner: small line | big word | line below. The big word fits about 12 characters.

count-days = { $n } { $n ->
    [one] день
    [few] дня
    *[many] дней
    }
count-hours = { $n } { $n ->
    [one] час
    [few] часа
    *[many] часов
    }
count-months = { $n } { $n ->
    [one] месяц
    [few] месяца
    *[many] месяцев
    }
count-years = { $n } { $n ->
    [one] год
    [few] года
    *[many] лет
    }
count-devices = { $n } { $n ->
    [one] устройство
    [few] устройства
    *[many] устройств
    }
count-devices-short = { $n } устр.

date = { $day } { $month ->
    [1] января
    [2] февраля
    [3] марта
    [4] апреля
    [5] мая
    [6] июня
    [7] июля
    [8] августа
    [9] сентября
    [10] октября
    [11] ноября
    *[12] декабря
    }

period-forever = Навсегда
for-forever = навсегда
for-month = на месяц
for-year = на год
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
traffic-unlimited = безлимитный трафик
traffic-unlimited-short = безлимит
traffic-monthly = { $traffic } в месяц
devices-unlimited = без лимита устройств
devices-unlimited-short = без лимита
own-ip = свой IP
own-ip-long = личный IP
price-free = бесплатно
price-monthly = { $price } в месяц
with-discount = { $text }, скидка { $percent }%

card-trial-offer = Попробуйте VPN | { $time } | бесплатно, { $limits }
card-trial-offer-free = Попробуйте VPN | Бесплатно | { $limits }
card-month-offer = VPN на месяц | { $price } | { $limits }
card-month-offer-discount = VPN на месяц, скидка { $percent }% | { $price } | { $limits }
card-no-offer = VPN | Тарифы | на месяц, 3, 6 или год
card-trial-over = Пробный период закончился | { $price } | за месяц, { $limits }
card-trial-over-no-offer = Пробный период закончился | Тарифы | на месяц, 3, 6 или год
card-trial-traffic-over = Пробный трафик закончился | { $price } | за месяц, { $limits }
card-trial-traffic-over-no-offer = Пробный трафик закончился | Тарифы | на месяц, 3, 6 или год
card-trial-unused = Пробный период | Ещё { $time } | Нажмите «{ btn-menu-connect }»
card-trial-used = Пробный период | Ещё { $time } | Понравилось? Месяц за { $price }
card-trial-used-no-offer = Пробный период | Ещё { $time } | { $limits }
card-paid = «{ $plan }» оплачен до { $date } | Ещё { $time } | { $limits }
card-paid-unused = «{ $plan }» оплачен до { $date } | Ещё { $time } | Нажмите «{ btn-menu-connect }»
card-paid-ending = Подписка закончится через | { $time } | Продлите, дни не сгорят
card-paid-endless = Тариф «{ $plan }» | Бессрочный | { $limits }
card-paid-over = Подписка «{ $plan }» | Закончилась | Продлите, чтобы включить VPN
card-paid-traffic-over = Трафик закончился | 0 ГБ | осталось из { $traffic }
card-disabled = Подписка | Отключена | Напишите в поддержку

card-devices = Мои устройства | { $used } из { $limit } |
card-devices-no-limit = Мои устройства | { $used } | без лимита устройств
card-invite = Скидка другу | { $percent }% | на первую оплату
card-invite-about = Приглашайте друзей | Награда |
card-more = | Ещё |
card-proxy = Прокси для | Telegram |
card-connect = Подключение | VPN |
card-subscription = | Подписка |
card-duration = Выберите срок для тарифа | { $plan } | { $limits }
card-duration-discount = Выберите срок, скидка { $percent }% | { $plan } | { $limits }
card-method = { $title } | { $price } | Выберите способ оплаты
card-crypto-asset = Выберите монету и сеть | Крипта |
card-confirm = { $title } | { $price } | { $how }
card-paid-now = | Оплачено |
card-trial-on = Пробный период | Включён | Осталось подключить VPN
card-failed = | Не вышло |
card-proxy-confirm = Прокси для Telegram | Pro | на { $time }
card-proxy-done = Прокси для Telegram | Готово |
card-promocode = | Промокод |
card-promocode-done = Промокод | Принят |

plans-note = Цена за месяц
plans-note-empty = Тарифы
plans-note-discount = Цена за месяц, скидка { $percent }% уже учтена
plans-note-discounts = Цена за месяц, ваша скидка уже учтена

title-plan-period = «{ $plan }» { $period }
btn-offer-new = Купить за { $price }
btn-offer-month = Купить месяц за { $price }

language-name = Русский
btn-app-buy-from = Купить от { $price }
btn-app-buy = Купить
coin-network = { $coin }, сеть { $network }
change-note = Новый тариф включится сразу после оплаты. Оставшиеся дни сохранятся.
change-note-endless = Новый тариф включится сразу после оплаты и заменит ваш бессрочный.
date-with-year = { $date } { $year } года
change-note-now = { $plan } включится сразу после оплаты и будет работать до { $until }. Оставшиеся дни { $old } пересчитаем по цене тарифов.
change-note-runs = { $plan } работает до { $until }, как и оплачено.
change-note-then = Потом включится { $next }, до { $end }.
card-language = Язык | Русский |
