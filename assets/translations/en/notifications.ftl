ntf-menu-refreshed = <i>Menu updated</i>
ntf-error-lost-context = <i>⚠️ Something went wrong. The chat was restarted.</i>
ntf-event-cancel-survey-prompt =
    <b>😕 The payment did not go through</b>

    What got in the way? One tap, and we will fix it.
ntf-source-survey-prompt =
    <b>How did you hear about us?</b>

    One tap will help us understand where to talk about Compono.
ntf-dedicated-ip-offer = 🎉 Your Ultra plan is active! Choose a country for your dedicated IP:
ntf-dedicated-ip-pick = 🌐 Choose a country for your dedicated IP:
ntf-dedicated-ip-accepted = Got it! We will connect your dedicated IP within 24 hours and send you a message when it works.
ntf-dedicated-ip-current =
    🌐 <b>Dedicated IP:</b> { $country ->
        [LT] 🇱🇹 Lithuania
        [SE] 🇸🇪 Sweden
        *[NL] 🇳🇱 Netherlands
    }

    It works on the server “{ $country ->
        [LT] 🇱🇹 Lithuania
        [SE] 🇸🇪 Sweden
        *[NL] 🇳🇱 Netherlands
    } · Выделенный IP” (Dedicated IP) in any VPN app: it is first in the server list. If it is not there, update the subscription in the app. If we have not yet told you that the IP is connected, we are still working on it: this takes up to 24 hours.
ntf-event-user-not-connected =
    <b>👋 Need help connecting?</b>

    We noticed that you have not connected to the VPN yet. It takes a couple of minutes: tap the button below, and we will guide you through every step.

    If you have questions, contact support. We are always here to help!
ntf-event-setup-reminder-24h =
    <b>👋 VPN is not connected yet</b>

    You started a trial period but have not connected yet. It is quick: open the connection page and follow three steps.

    Having trouble? Contact support, and we will help.
ntf-event-setup-checkin =
    <b>Did it connect?</b>

    You started setting up the VPN. Were you able to turn it on?
ntf-setup-checkin-connected =
    <b>Great, we are glad everything works! 🎉</b>

    Your trial period will end soon. To keep the VPN on, buy a subscription for 30 days.
ntf-setup-checkin-not-connected =
    <b>Let’s sort it out</b>

    Try these steps in order:
    1. In the server list, switch between “Белый список” (Whitelist) and “Direct”: different options work with different mobile and internet providers.
    2. Update the subscription in the app.
    3. Try another app. You will find links on the connection page.

    Still not working? Contact support. We are here to help.
ntf-event-user-expiring =
    { $is_trial ->
    [0]
    <b>⚠️ Your subscription ends in { unit-day }.</b>

    Renew it in advance to keep your access!
    *[1]
    <b>⚠️ Your trial period ends in { unit-day }.</b>

    Buy a subscription to keep your access!
    }
ntf-event-user-expired =
    <b>⛔ Access is paused. The VPN does not work.</b>

    { $is_trial ->
    [0] Your subscription has ended. Renew it to keep using the VPN!
    *[1]
    Your free trial period has ended. Buy a subscription to keep using the service!
    }
ntf-event-user-expired-offer =
    <b>⛔ Your trial period has ended. The VPN does not work.</b>

    🎁 We are giving you 30% off the first month of your subscription. This is a one-time offer. After that, the usual price applies.
ntf-event-user-expired-ago =
    <b>⛔ Access is paused. The VPN does not work.</b>

    { $is_trial ->
    [0] Your subscription ended { unit-day } ago. Renew it to keep using the service!
    *[1] Your free trial period ended { unit-day } ago. Buy a subscription to keep using the service!
    }
ntf-event-user-limited =
    <b>⛔ Access is paused. The VPN does not work.</b>

    You have used all your data. { $is_trial ->
    [0] { $traffic_strategy ->
        [NO_RESET] Renew your subscription to reset your data allowance and keep using the service!
        *[RESET] Your data allowance will reset in { $reset_time }. You can also renew your subscription to reset your data allowance.
        }
    *[1] { $traffic_strategy ->
        [NO_RESET] Buy a subscription to keep using the service!
        *[RESET] Your data allowance will reset in { $reset_time }. You can also buy a subscription to use the service without limits.
        }
    }
ntf-event-user-referral-attached =
    <b>🎉 You invited a friend!</b>
    
    <blockquote>
    <b>{ $name }</b> joined with your invite link! If they pay for 3 months or a year, you will get a bigger reward.
    </blockquote>
ntf-event-user-referral-invitee-reward =
    <b>🎁 You have an invitation discount!</b>

    <blockquote>
    You will automatically get <b>{ $discount }%</b> off your first payment.
    </blockquote>
ntf-event-user-loyalty-reward =
    <b>Thank you for being with Compono VPN from the very beginning.</b>

    <blockquote>
    We added <b>{ $days } days</b> to your active subscription and gave you
    a <b>{ $discount }% personal discount</b> on future payments.
    </blockquote>
ntf-event-user-referral-reward =
    <b>💰 You got a reward!</b>
    
    <blockquote>
    <b>{ $name }</b> made a payment. You got <b>{ $value } { $reward_type ->
    [POINTS] { $value -> 
        [one] point
        *[other] points
        }
    [EXTRA_DAYS] extra { $value -> 
        [one] day
        *[other] days
        }
    *[OTHER] { $reward_type }
    }</b> for your subscription!
    </blockquote>
ntf-event-user-referral-reward-subscription =
    <b>🎉 You got access for inviting a friend!</b>

    <blockquote>
    <b>{ $name }</b> made a payment, and we gave you a subscription for <b>{ $value } { $value ->
        [one] day
        *[other] days
        }</b>. You do not need your own subscription for this.
    </blockquote>

    <i>Tap the button below to connect.</i>
ntf-event-user-referral-reward-banked =
    <b>💰 Your saved reward has been added!</b>

    <blockquote>
    Now that you have an active subscription, we added <b>{ $value } { $value ->
        [one] extra day
        *[other] extra days
        }</b> to it from the invitation reward you earned earlier!
    </blockquote>
ntf-command-paysupport = 💸 <b>To request a refund, contact our support.</b>
ntf-command-help = 🆘 <b>Tap the button below to contact support. We will help solve your problem.</b>
ntf-channel-join-required = ❇️ Join our channel and get <b>free days, special offers and news</b>! After joining, tap “Confirm”.
ntf-channel-join-required-left = ⚠️ You left our channel! Join it to be able to use the bot.
ntf-channel-incentive = ❇️ Join our channel and get an extra <b>{ $percent }%</b> off VPN payments. The discount applies automatically while you are in the channel.
ntf-rules-accept-required = ⚠️ <b>Before using the service, please read and accept its <a href="{ $url }">Terms of Use</a>.</b>
ntf-channel-join-error = <i>⚠️ We can’t see you in the channel. Check that you have joined and try again.</i>
ntf-throttling-many-requests = <i>⚠️ You are sending too many requests. Please wait a little.</i>
ntf-invite-withdraw-points-error = ❌ You do not have enough points to exchange.
ntf-access-denied = <i>🚧 The bot is under maintenance, please try again later.</i>
ntf-access-denied-registration = <i>❌ Registration of new users is closed.</i>
ntf-access-denied-only-invited = <i>❌ New users can register only with an invitation from another user.</i>
ntf-access-denied-purchasing = <i>🚧 The bot is under maintenance. You will get a message when it is available again.</i>
ntf-access-allowed = <i>❇️ All bot features are available again. Thank you for waiting.</i>
ntf-subscription-plans-not-available = <i>❌ No plans available.</i>
ntf-subscription-gateways-not-available = <i>❌ No payment methods available.</i>
ntf-subscription-renew-plan-unavailable = <i>❌ Your plan is outdated and cannot be renewed.</i>
ntf-subscription-payment-creation-failed = <i>❌ Could not create the payment, please try again later.</i>
ntf-proxy-already-included = <i>🎁 A personal proxy is already included in your Compono VPN subscription. You do not need to buy it.</i>
ntf-trial-auto-assigned =
    <b>✅ Your trial period is active!</b>

    To start using our service, tap the button below and follow the guide!
ntf-trial-unavailable = <i>❌ The trial period is temporarily unavailable.</i>
ntf-trial-already-used = <i>❌ You have already used the trial period.</i>
ntf-promocode-not-found = <i>❌ Promo code not found.</i>
ntf-promocode-activated = <i>✅ Promo code <code>{ $code }</code> accepted!</i>
ntf-promocode-inactive = <i>❌ This promo code is not active.</i>
ntf-promocode-expired = <i>❌ This promo code has expired.</i>
ntf-promocode-depleted = <i>❌ This promo code has reached its usage limit.</i>
ntf-promocode-already-activated = <i>❌ You have already used this promo code.</i>
ntf-promocode-not-available = <i>❌ This promo code is not available to you.</i>
ntf-promocode-type-not-supported = <i>❌ This type of reward is not supported yet.</i>
ntf-promocode-no-subscription = <i>❌ You need an active subscription to use this promo code.</i>
ntf-promocode-already-has-subscription = <i>❌ You already have an active subscription.</i>
ntf-promocode-activation-failed = <i>❌ Could not apply the promo code. Please try again later.</i>
ntf-payment-nudge =
    <b>Payment is not complete</b>

    { $stars ->
    [1] Your “{ $plan }” order for { $price } is still waiting for you. Tap the button below to pay with Telegram Stars.
    *[0] Your “{ $plan }” order for { $price } is still waiting for you. Go back to the same payment or choose another method: if the bank page froze, another one usually helps.
    }
ntf-crypto-underpaid =
    <b>⏳ Only part of the amount arrived</b>

    We received { $received } of { $expected } { $token }. Still missing: { $missing } { $token }.

    Open the same payment page and send the rest on the { $network } network. Your subscription will be activated automatically when the full amount arrives.
ntf-crypto-expired =
    <b>⌛ The time to pay has run out</b>

    The transfer of { $expected } { $token } did not arrive. Your subscription has not changed.

    If you have already sent the full amount, do nothing: it will be counted when it arrives. If not, start the payment again.
ntf-crypto-expired-underpaid =
    <b>⚠️ The payment closed: only part of the amount arrived</b>

    We received { $received } of { $expected } { $token }, so your subscription was not activated.

    Write to us, and we will sort out this payment.
ntf-crypto-needs-review =
    <b>🔎 Payment received, but your plan has not changed</b>

    The payment of ${ $expected } arrived when you already had a different plan. We did not change anything and will check the payment manually.

    Write to us and tell us which plan you need.
ntf-recovery-offer =
    <b>🎁 30% off the first month</b>

    The payment did not go through. It happens. We are giving you 30% off the first month: { $stars_only ->
    [1] tap the button, choose a plan and pay with Telegram Stars.
    *[0] tap the button and choose a payment method.
    } This is a one-time offer. After that, the usual price applies.
