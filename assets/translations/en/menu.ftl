count-days = { $n } { $n ->
    [one] day
    *[other] days
    }
count-hours = { $n } { $n ->
    [one] hour
    *[other] hours
    }
count-months = { $n } { $n ->
    [one] month
    *[other] months
    }
count-years = { $n } { $n ->
    [one] year
    *[other] years
    }
count-devices = { $n } { $n ->
    [one] device
    *[other] devices
    }
count-devices-short = { $n } dev.
date = { $day } { $month ->
    [1] January
    [2] February
    [3] March
    [4] April
    [5] May
    [6] June
    [7] July
    [8] August
    [9] September
    [10] October
    [11] November
    *[12] December
    }
period-forever = Forever
for-forever = forever
for-month = for a month
for-year = for a year
for-days = for { count-days }
for-months = for { count-months }
for-years = for { count-years }
plan-start = Start
plan-pro = Pro
plan-max = Max
plan-ultra = Ultra
plan-quoted = “{ $plan }”
traffic-gb = { $amount } GB
traffic-tb = { $amount } TB
traffic-unlimited = unlimited data
traffic-unlimited-short = unlimited
traffic-monthly = { $traffic } a month
devices-unlimited = unlimited devices
devices-unlimited-short = unlimited
own-ip = own IP
own-ip-long = personal IP
price-free = free
price-monthly = { $price } a month
with-discount = { $text }, { $percent }% off
card-trial-offer = Try VPN | { $time } | free, { $limits }
card-trial-offer-free = Try VPN | Free | { $limits }
card-month-offer = VPN for a month | { $price } | { $limits }
card-month-offer-discount = VPN for a month, { $percent }% off | { $price } | { $limits }
card-no-offer = VPN | Plans | for 1, 3, 6 or 12 months
card-trial-over = Trial period ended | { $price } | for a month, { $limits }
card-trial-over-no-offer = Trial period ended | Plans | for 1, 3, 6 or 12 months
card-trial-traffic-over = No trial data left | { $price } | for a month, { $limits }
card-trial-traffic-over-no-offer = No trial data left | Plans | for 1, 3, 6 or 12 months
card-trial-unused = Trial period | { $time } left | Tap “{ btn-menu-connect }”
card-trial-used = Trial period | { $time } left | Like it? A month for { $price }
card-trial-used-no-offer = Trial period | { $time } left | { $limits }
card-paid = { $plan }, paid until { $date } | { $time } left | { $limits }
card-paid-unused = { $plan }, paid until { $date } | { $time } left | Tap “{ btn-menu-connect }”
card-paid-ending = Subscription ends in | { $time } | Renew and keep your days
card-paid-endless = { $plan } plan | No end date | { $limits }
card-paid-over = { $plan } subscription | Ended | Renew to turn on VPN
card-paid-traffic-over = No data left | 0 GB | left of { $traffic }
card-disabled = Subscription | Disabled | Contact support
card-devices = My devices | { $used } of { $limit } |
card-devices-no-limit = My devices | { $used } | unlimited devices
card-invite = Discount for a friend | { $percent }% | on the first payment
card-invite-about = Invite friends | Reward |
card-more = | More |
card-proxy = Proxy for | Telegram |
card-connect = Connect | VPN |
card-subscription = | Subscription |
card-duration = Choose a period for the plan | { $plan } | { $limits }
card-duration-discount = Choose a period, { $percent }% off | { $plan } | { $limits }
card-method = { $title } | { $price } | Choose a payment method
card-crypto-asset = Choose a coin and network | Crypto |
card-confirm = { $title } | { $price } | { $how }
card-paid-now = | Paid |
card-trial-on = Trial period | Active | One step left: connect VPN
card-failed = | Didn’t work |
card-proxy-confirm = Telegram proxy | Pro | for { $time }
card-proxy-done = Telegram proxy | Ready |
card-promocode = | Promo code |
card-promocode-done = Promo code | Accepted |
plans-note = Price per month
plans-note-empty = Plans
plans-note-discount = Price per month, { $percent }% discount included
plans-note-discounts = Price per month, your discount included
title-plan-period = { $plan } plan { $period }
btn-offer-new = Buy for { $price }
btn-offer-month = Buy a month for { $price }
language-name = English
btn-app-buy-from = Buy from { $price }
btn-app-buy = Buy
coin-network = { $coin }, { $network } network
change-note = The new plan will start right after payment. You will keep your remaining days.
change-note-endless = The new plan will start right after payment and replace your current plan, which has no end date.
date-with-year = { $date } { $year }
change-note-now = { $plan } will start right after payment and run until { $until }. We will convert your remaining { $old } days by the price of the plans.
change-note-runs = { $plan } runs until { $until }, as you paid for.
change-note-then = Then { $next } will start and run until { $end }.
card-language = Language | English |
