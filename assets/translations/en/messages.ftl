msg-ruble-payments-note = <i>Payment in rubles is not available right now. If you want to pay in rubles, tap “Talk to a person”.</i>
msg-beta-tester-enrolled =
    🧪 <b>Done, you are now a Compono beta tester!</b>

    We gave you early access to new protocols and features, including Hysteria2.

    Update the subscription profile in your VPN app to see the new connections in the list.
msg-beta-tester-already-enrolled =
    🧪 <b>You are already in the beta testing program.</b>

    Early access is active. If you do not see Hysteria2 yet, update the subscription profile in your VPN app.
msg-beta-tester-ineligible =
    🧪 Beta testing is available to users with an active paid subscription.

    Buy or renew a subscription and tap the button again.
msg-cancel-survey-other-prompt = ✍️ Tell us in a few words what happened. We will read it.
msg-cancel-survey-thanks = 🙏 Thank you for your answer! We will take it into account.
msg-cancel-survey-already-answered = You have already answered, thank you!
msg-tv-pair-confirm =
    📺 <b>Connect the TV?</b>

    Code <code>{ $code }</code>. Tap only if this code is on your TV screen right now.
msg-tv-pair-attached = ✅ Done. The TV will ask you to confirm the connection. Confirm it with the remote.
msg-tv-pair-no-subscription =
    📺 You need an active subscription to use the VPN on a TV.

    Buy one and tap “Connect” again. The code <code>{ $code }</code> works for 10 minutes after it appears on the screen.
msg-tv-pair-expired = ⌛ The code has expired. Refresh it on the TV and scan it again.
msg-tv-pair-used = This code has already been used.
msg-tv-pair-rate-limited = Too many attempts, please wait a few minutes.
msg-tv-pair-failed = Could not connect the TV. Please try again.
msg-tv-pair-cancelled = Cancelled. The TV is not connected.
msg-web-link-confirm =
    🔗 <b>Link the subscription to this Telegram account?</b>

    It will appear in the bot: here you can connect devices, renew it and get reminders. Tap only if this is your purchase.
msg-web-link-done = ✅ Done. The subscription is linked to this Telegram account.
msg-web-link-not-found = ⌛ The link did not work: it has expired, or its subscription is no longer active. Contact support, and we will help.
msg-web-link-used = This subscription is already linked to another Telegram account. If it was not you, contact support.
msg-web-link-active-subscription = You already have an active subscription in the bot, so we did not link the second one. Both still work. To combine them, contact support.
msg-web-link-email-unconfirmed = There was already a subscription for this email, so we need to make sure the email is yours. Write to support from this email, and we will link the subscription. Access through your link works as before.
msg-web-link-failed = Could not link the subscription. Please try again.
msg-web-link-cancelled = Cancelled. The subscription is not linked.
msg-recovery-offer-unavailable = This offer is no longer available.
msg-recovery-offer-failed = Could not open the offer. Please try again.
msg-source-survey-thanks = 🙏 Thank you! This helps us.
msg-source-survey-already-answered = You have already answered, thank you!
msg-dedicated-ip-not-ultra = A dedicated IP is available on the Ultra plan.
msg-dedicated-ip-already = You have already chosen a country: { $country ->
    [LT] 🇱🇹 Lithuania
    [SE] 🇸🇪 Sweden
    *[NL] 🇳🇱 Netherlands
}
msg-main-menu =
    { $status ->
    [LIMITED] { $reset_time ->
        [0] { empty }
        *[HAS] Your data allowance will reset in { $reset_time }. Don’t want to wait? Switch to a bigger plan.
        }
    *[OTHER] { empty }
    }
msg-menu-devices =
    { $devices_empty ->
    [1] Nothing here yet. Connect VPN, and your device will appear here.
    *[0] To disconnect a device, tap ❌ next to it. Need more devices? Change your plan.
    }
msg-menu-connect = The guide shows every step. If you already have a VPN app, just get the link.
msg-menu-connect-more = Tap “QR code” and point the other device’s camera at it. If that device already has a VPN app, just get the link.
msg-menu-connect-qr = Point the other device’s camera at the code. Do not send it to anyone: whoever has it can use your subscription.
msg-menu-connect-link =
    Your connection link:

    <code>{ $url }</code>

    Copy it and paste it into a VPN app, for example Hiddify or v2rayNG. Do not send it to anyone: it lets people use your subscription.
msg-menu-info = { frg-user }
msg-menu-invite =
    Send your link to a friend. If they pay for 3 months or a year, you will get <b>{ $long_reward_amount } days of VPN</b>. You can invite friends even without your own subscription.

    Joined with your link: { $referrals }
    Paid: { $payments }
    { $reward_type ->
    [POINTS] Your points: { $points }
    *[EXTRA_DAYS] { empty }
    }
msg-menu-invite-about =
    <b>🎁 About the reward</b>

    <b>✨ How to get the reward:</b>
    <blockquote>
    { $accrual_strategy ->
    [ON_FIRST_PAYMENT] You get a reward for the first subscription purchase made by a user you invited.
    [ON_EACH_PAYMENT] You get a reward each time a user you invited buys or renews a subscription.
    *[OTHER] { $accrual_strategy }
    }
    </blockquote>

    <b>🎟 What your friend gets:</b>
    <blockquote>
    <b>{ $invitee_discount }%</b> off the first payment with your link.
    </blockquote>

    <b>💎 What you get:</b>
    <blockquote>
    You get the reward even if you have no subscription of your own. In that case, we give you a new one.

    { $max_level -> 
    [1] For friends you invited: { $reward_level_1 }
    *[MORE]
    { $identical_reward ->
    [0]
    1️⃣ For your friends: { $reward_level_1 }
    2️⃣ For people your friends invited: { $reward_level_2 }
    *[1]
    For your friends and people they invited: { $reward_level_1 }
    }
    }
    If a friend pays for a plan of <b>{ $long_reward_min_days }+ days</b>, you will get <b>{ $long_reward_amount } days</b> of VPN.

    { $reward_strategy_type ->
    [AMOUNT] { $reward_type ->
        [POINTS] { space }
        [EXTRA_DAYS] <i>(All extra days are added to your current subscription)</i>
        *[OTHER] { $reward_type }
    }
    [PERCENT] { $reward_type ->
        [POINTS] <i>(Points as a percentage of the price of the subscription they bought)</i>
        [EXTRA_DAYS] <i>(Extra days as a percentage of the subscription they bought)</i>
        *[OTHER] { $reward_type }
    }
    *[OTHER] { $reward_strategy_type }
    }
    </blockquote>
msg-invite-reward = { $value }{ $reward_strategy_type ->
    [AMOUNT] { $reward_type ->
        [POINTS] { space }{ $value -> 
            [one] point
            *[other] points
            }
        [EXTRA_DAYS] { space }extra { $value -> 
            [one] day
            *[other] days
            }
        *[OTHER] { $reward_type }
    }
    [PERCENT] % { $reward_type ->
        [POINTS] in points
        [EXTRA_DAYS] in extra days
        *[OTHER] { $reward_type }
    }
    *[OTHER] { $reward_strategy_type }
    }
msg-subscription-new-success = One step left: connect VPN. Tap the button below to open the guide.
msg-subscription-renew-success = Your subscription has been renewed for { $added_duration }.
msg-subscription-crypto-asset = <i>1 USDC or 1 USDT = $1.</i>
msg-subscription-confirm =
    { $crypto_asset ->
    [0] { empty }
    *[HAS] <b>Pay in</b>: { $crypto_asset }

    <i>Send the exact amount shown on the payment page, on the same network. The payment page closes one hour after it is created.</i>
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
msg-subscription-trial = Tap the button below to open the guide.
msg-subscription-success =
    { $purchase_type ->
    [NEW] { msg-subscription-new-success }
    [RENEW] { msg-subscription-renew-success }
    [CHANGE] { msg-subscription-change-success }
    *[OTHER] { $purchase_type }
    }
msg-subscription-change-success = Done, you are now on the “{ $plan_name }” plan.
msg-proxy-confirm =
    <b>⭐ Pro proxy for 30 days</b>
    { $stars_only ->
    [1] <b>{ $price }</b>, payment with Telegram Stars.
    *[0] <b>{ $price }</b>.
    }

    After payment, the connect button will appear here.

    { $stars_only ->
    [1] { msg-ruble-payments-note }
    *[0] { empty }
    }
msg-subscription-failed = We already know about the error. Try again in a couple of minutes or contact support.
msg-subscription-promocode = Send your promo code in this chat.
msg-subscription-promocode-success =
    Promo code <code>{ $code }</code> accepted.

    { $has_subscription ->
    [0] The discount will apply to your next purchase.
    *[1] { msg-subscription-new-success }
    }
msg-widget-card-caption = The card did not open? Update Telegram.
plan-dedicated-ip-feature = 🌐 personal IP (Sweden or Netherlands)
