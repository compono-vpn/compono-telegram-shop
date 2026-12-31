btn-help-connect = 🔌 VPN won’t connect
btn-help-paid = 🧾 I paid but have no subscription
btn-help-pay = 💳 I can’t pay
btn-help-link = 🔗 The link does not open
btn-help-website = 🌍 Website purchase
btn-help-dedicated-ip = 🌐 Dedicated IP
btn-help-person = 👤 Talk to a person
btn-help-reply = ✍️ Reply
btn-help-solved = ✅ That helped
btn-help-guide = 🚀 Open the guide
btn-help-plans = 💳 Choose a plan
msg-help-main =
    <b>🛟 Help</b>

    Choose what happened. I will check your subscription, payment and the servers right away.

    Have another question or want a refund? Tap “Talk to a person”.
help-pay-not-applied = ⚠️ I can see your payment, but I could not confirm that it renewed your subscription. You do not need to pay again. Talk to a person: everything I checked will already be in the message.
help-pay-activating = ⏳ Payment received. Your subscription is being activated. This usually takes up to a minute. Open this section again a little later and do not pay twice.
help-pay-pending = ⏳ The invoice was created, but the payment has not arrived yet. If you have already paid, wait a few minutes, open this section again and do not pay twice.
help-pay-pending-reason = { $plan_state ->
    [expired] Your subscription ended on { $plan_date }.
    [limited] You have used all the data in your plan.
    *[other] This account has no active subscription yet.
    }
help-pay-unknown = I could not check the payment right now. If you have already paid, do not pay twice. Wait a few minutes or talk to a person.
help-plan-out-of-traffic = You have a subscription, but you have used all the data in your plan, so the VPN does not work. You can choose a plan with more data.
help-plan-works = ✅ Your “{ $plan_name }” subscription is active { $plan_until }.
help-plan-refresh = If the app shows the old end date, update the subscription in the app. Still not right? Delete it from the app and add it again using the guide.
msg-help-connect =
    <b>🔌 VPN won’t connect</b>

    { $plan_view ->
    [none] This account has no subscription. To use the VPN, choose a plan. If you bought it on the website, go back and open “Website purchase”.
    [expired] Your subscription ended on { $plan_date }, so the VPN does not work. Renew it, and everything will work again.
    [limited] { help-plan-out-of-traffic }
    [disabled] Your subscription is disabled right now. Talk to a person, and we will sort it out.
    [not_applied] { help-pay-not-applied }
    [activating] { help-pay-activating }
    [pending] { help-pay-pending-reason }

    { help-pay-pending }
    [unknown] { help-pay-unknown }
    *[active] ✅ Your subscription is active { $plan_until }.
    }

    { $servers_state ->
    [all_down] ⚠️ Our servers have a problem right now. You do not need to change anything in the app.
    [partly_down] ⚠️ Not working right now: { $servers_down }. Choose another country in the app.
    [degraded] Some servers are not responding right now. If one server does not connect, choose another.
    [up] ✅ The servers are working.
    *[unknown] I could not check the servers right now.
    }

    { $show_steps ->
    [0] { empty }
    *[1] Try these steps in order:
    1. Update the subscription in the app.
    2. In the server list, choose “Белый список” (Whitelist). If it is already chosen, try “Direct”: different options work with different mobile and internet providers.
    3. Choose another country.
    4. Turn off other VPNs and restart the app.
    }
msg-help-paid =
    <b>🧾 I paid but have no subscription</b>

    { $payment_state ->
    [applied] ✅ Payment received.
    [activating] { help-pay-activating }
    [pending] { help-pay-pending }
    [not_applied] { help-pay-not-applied }
    [ended] Your last payment was received, but the period it covered has already ended. To use the VPN again, renew your subscription.
    [failed] The last invoice was cancelled or not paid. If the money was taken anyway, do not pay twice. Talk to a person and attach the receipt.
    [refunded] Your last payment was refunded, so it does not renew your subscription. If this is a mistake, talk to a person.
    [none] { $has_paid_plan ->
        [1] I can’t see a payment through the bot, but you have a subscription.
        *[0] I can’t see a payment on this Telegram account. If you bought on the website, go back and open “Website purchase”. If you paid here, talk to a person and attach the receipt.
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
    <b>💳 I can’t pay</b>

    { $payment_state ->
    [not_applied] { help-pay-not-applied }
    [activating] { help-pay-activating }
    [pending] { help-pay-pending }

    If the money was not taken, open “More”, then “Subscription and promo code”, create a new invoice and choose another payment method.
    [unknown] { help-pay-unknown }
    *[other] If the money has already been taken, do not pay twice. Talk to a person.

    If it has not been taken, try these steps in order:
    1. Create a new invoice: the old one stops working after 30 minutes.
    2. Choose another payment method, if there is one on the screen.
    3. Try without another VPN.

    Still not working? Talk to a person and say what error you see.
    }
msg-help-link =
    <b>🔗 The link does not open</b>

    { $plan_view ->
    [link] Here is your subscription link:

    <code>{ $url }</code>

    Tap it to copy, then paste it into your VPN app instead of the old one. Do not send it to anyone: it lets people use your subscription.
    [limited] { help-plan-out-of-traffic }
    [expired] Your subscription ended on { $plan_date }, so the link does not work. Renew your subscription, and it will open again.
    [disabled] Your subscription is disabled right now. Talk to a person, and we will sort it out.
    [not_applied] { help-pay-not-applied }
    [activating] { help-pay-activating }
    [pending] { help-pay-pending-reason }

    { help-pay-pending }
    [none] This account has no subscription right now, so there is no link. Choose a plan. If you bought it on the website, go back and open “Website purchase”.
    *[unknown] I could not check your subscription right now. Talk to a person. You do not need to pay again.
    }
msg-help-website =
    <b>🌍 Website purchase</b>

    A subscription from the website also works without Telegram: the connection link is on the page you see after payment.

    { $has_paid_plan ->
    [1] This account already has a “{ $plan_name }” subscription, active { $plan_until }. If this is what you bought, you do not need to link anything.
    *[0] { empty }
    }

    To see it here, tap “Link Telegram” on the same page.

    Already closed the page? Talk to a person and give the email you used for the purchase.
msg-help-dedicated-ip =
    <b>🌐 Dedicated IP</b>

    This is a separate internet address just for you: other customers do not use it.

    { $is_ultra ->
    [1] It is included in your plan. To choose a country, open “Subscription and promo code” and tap “Dedicated IP”. We will connect it within 24 hours and send you a message.

    Then it will appear first in the server list. If it is not there, update the subscription in the app.
    *[0] It is included in the Ultra plan.
    }

    Not working? Talk to a person.
msg-help-solved =
    <b>✅ Great!</b>

    If you need anything else, help is always here.
msg-help-person =
    <b>👤 Write to us</b>

    Describe what happened right here in this chat. You can attach a screenshot or a receipt.

    A person will answer you, and the answer will come here.

help-support-write = Write your reply right here in this chat. You can attach a screenshot or a receipt.
help-support-received = ✅ Message received. The answer will come here. Want to add something? Just write again.
help-support-unsupported = You can send text, a picture or a PDF up to 5 MB here.
help-support-too-many = ⚠️ This message was not sent: too many messages in a row. Please try again later.
help-support-failed = ⚠️ The message was not sent. Try again or write to support@componovpn.com.
help-support-reply = 💬 Support reply

help-person-general = Hello! I need help.
help-person-topic =
    Hello! I need help: { $topic }.
    Subscription: { $plan }.
    { $extra }
help-topic-connect = VPN won’t connect
help-topic-paid = I paid but have no subscription
help-topic-pay = I can’t pay
help-topic-link = the link does not open
help-topic-website = website purchase
help-topic-dedicated-ip = dedicated IP
help-topic-refund = refund
help-topic-points = points withdrawal
help-topic-general = another question
help-until = until { $date }
help-until-unlimited = with no end date
help-plan-none = none
help-plan-trial = trial, { $until }
help-plan-active = “{ $name }”, { $until }
help-plan-expired = “{ $name }”, ended on { $date }
help-plan-limited = “{ $name }”, no data left
help-plan-disabled = “{ $name }”, disabled
help-extra-payment = Last payment: { $state ->
    [applied] received
    [pending] waiting
    [not_applied] received, but the renewal was not confirmed
    [activating] received, the subscription is being activated
    [ended] received, the period has ended
    [failed] cancelled or failed
    [refunded] refunded
    [none] not found
    *[unknown] could not check
    }.
help-extra-servers = Servers: { $state ->
    [up] working
    [degraded] some are not responding
    [partly_down] not working: { $down }
    [all_down] all down
    *[unknown] could not check
    }.
