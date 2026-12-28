# Errors
ntf-menu-refreshed = <i>Меню обновлено</i>
ntf-error-lost-context = <i>⚠️ Произошла ошибка. Диалог перезапущен.</i>
ntf-error-log-not-found = <i>⚠️ Ошибка: Лог файл не найден.</i>


# Events
ntf-event-error =
    #EventError

    <b>🔅 Событие: Произошла ошибка!</b>

    { frg-build-info }

    { $user -> 
    [1]
    { hdr-user }
    { frg-user-info }
    *[0] { space }
    }

    { hdr-error }
    <blockquote>
    { $error }
    </blockquote>

ntf-event-error-remnawave =
    #EventError

    <b>🔅 Событие: Ошибка при подключении к Remnawave!</b>

    <blockquote>
    Без активного подключения корректная работа бота невозможна!
    </blockquote>

    { frg-build-info }

    { hdr-error }
    <blockquote>
    { $error }
    </blockquote>

ntf-event-error-webhook =
    #EventError

    <b>🔅 Событие: Зафиксирована ошибка вебхука!</b>

    { hdr-error }
    <blockquote>
    { $error }
    </blockquote>

ntf-event-bot-startup =
    #EventBotStarted

    <b>🔅 Событие: Бот запущен!</b>

    <blockquote>
    • <b>Режим доступа</b>: { access-mode }
    • <b>Покупки</b>: { $purchases_allowed ->
    [0] запрещены
    *[1] разрешены
    }.
    • <b>Регистрация</b>: { $registration_allowed ->
    [0] запрещена
    *[1] разрешена
    }.
    </blockquote>

ntf-event-bot-shutdown =
    #EventBotShutdown

    <b>🔅 Событие: Бот остановлен!</b>

ntf-event-new-user =
    #EventNewUser

    <b>🔅 Событие: Новый пользователь!</b>

    { hdr-user }
    { frg-user-info }

    { $source ->
    [0] { empty }
    *[HAS]
    <b>📍 Источник:</b> { $source }
    }

    { $has_referrer ->
    [0] { empty }
    *[HAS]
    <b>🤝 Реферер:</b>
    <blockquote>
    • <b>ID</b>: <code>{ $referrer_user_id }</code>
    • <b>Имя</b>: { $referrer_user_name } { $referrer_username ->
        [0] { empty }
        *[HAS] (<a href="tg://user?id={ $referrer_user_id }">@{ $referrer_username }</a>)
    }
    </blockquote>
    }

ntf-event-payment-refunded =
    #EventPaymentRefunded

    <b>💸 Событие: Возврат платежа!</b>

    <blockquote>
    • <b>Платёж</b>: <code>{ $payment_id }</code>
    • <b>Шлюз</b>: { $gateway_type }
    • <b>Сумма</b>: { $final_amount }{ $currency }
    • <b>Источник</b>: { $source } ({ $event })
    </blockquote>

    <b>👤 Пользователь:</b>
    <blockquote>
    • <b>ID</b>: <code>{ $user_id }</code>
    • <b>Имя</b>: <a href="tg://user?id={ $user_id }">{ $user_name }</a>
    </blockquote>

    <b>📦 Тариф:</b>
    <blockquote>
    • <b>Название</b>: { $plan_name }
    • <b>Срок</b>: { $plan_duration } дн. ({ $purchase_type })
    </blockquote>

    <b>🔒 Что снято:</b>
    <blockquote>
    • { $revocation ->
        [subscription_expired] Подписка закончена
        [subscription_shortened] Подписка сокращена
        [already_expired] Подписка уже закончилась
        [proxy_shortened] Прокси сокращены
        [proxy_expired] Прокси закончены
        [not_granted] Платёж не был выдан
        [none] Подписка не найдена
       *[other] { $revocation }
    }
    • <b>Действует до</b>: { $expire_at }
    • <b>Проверить</b>: { $flags }
    </blockquote>

ntf-event-web-payment-refunded =
    #EventWebPaymentRefunded

    <b>💸 Событие: Возврат платежа на сайте!</b>

    <blockquote>
    • <b>Платёж</b>: <code>{ $payment_id }</code>
    • <b>Шлюз</b>: { $gateway_type }
    • <b>Сумма</b>: { $final_amount }{ $currency }
    • <b>Email</b>: { $email }
    • <b>Источник</b>: { $source } ({ $event })
    </blockquote>

    <b>📦 Тариф:</b> { $plan_name }, { $plan_duration } дн.

    <b>🔒 Что снято:</b>
    <blockquote>
    • { $revocation ->
        [subscription_expired] Подписка закончена
        [subscription_shortened] Подписка сокращена
        [already_expired] Подписка уже закончилась
        [not_granted] Платёж не был выдан
        [manual_required] Нужно снять доступ вручную
       *[other] { $revocation }
    }
    • <b>Действует до</b>: { $expire_at }
    • <b>Проверить</b>: { $flags }
    </blockquote>

ntf-event-payment-refund-partial =
    #EventPaymentRefundPartial

    <b>💸 Событие: Частичный возврат платежа!</b>

    <blockquote>
    • <b>Платёж</b>: <code>{ $payment_id }</code>
    • <b>Шлюз</b>: { $gateway_type }
    • <b>Событие</b>: { $event }
    • <b>Возвращено всего</b>: { $refunded_amount }{ $currency }
    </blockquote>

    Подписка не изменена. Решите вручную.

ntf-event-payment-disputed =
    #EventPaymentDisputed

    <b>⚠️ Событие: Платёж на проверке!</b>

    <blockquote>
    • <b>Платёж</b>: <code>{ $payment_id }</code>
    • <b>Шлюз</b>: { $gateway_type }
    • <b>Событие</b>: { $event }
    </blockquote>

    Подписка не изменена. Если проверка закончится возвратом, доступ снимется сам.

ntf-event-payment-webhook-unknown =
    #EventPaymentWebhookUnknown

    <b>⚠️ Событие: Неизвестное событие платёжного шлюза!</b>

    <blockquote>
    • <b>Шлюз</b>: { $gateway_type }
    • <b>Деталь</b>: { $detail }
    </blockquote>

    Событие сохранено и не обработано. Проверьте документацию шлюза.

ntf-event-subscription-trial =
    #EventTrialGetted

    <b>🔅 Событие: Получение пробной подписки!</b>

    { hdr-user }
    { frg-user-info }

    { hdr-plan }
    { frg-plan-snapshot }

ntf-event-subscription-new =
    #EventSubscriptionNew

    <b>🔅 Событие: Покупка подписки!</b>

    { hdr-payment }
    { frg-payment-info }

    { hdr-user }
    { frg-user-info }

    { hdr-plan }
    { frg-plan-snapshot }

ntf-event-subscription-renew =
    #EventSubscriptionRenew

    <b>🔅 Событие: Продление подписки!</b>

    { hdr-payment }
    { frg-payment-info }

    { hdr-user }
    { frg-user-info }

    { hdr-plan }
    { frg-plan-snapshot }

ntf-event-subscription-change =
    #EventSubscriptionChange

    <b>🔅 Событие: Изменение подписки!</b>

    { hdr-payment }
    { frg-payment-info }

    { hdr-user }
    { frg-user-info }

    { hdr-plan }
    { frg-plan-snapshot-comparison }

ntf-event-web-new-user =
    #EventWebNewUser

    <b>🔅 Событие: Новый пользователь на сайте!</b>

    { hdr-web-user }
    { frg-web-user }

ntf-event-web-subscription-new =
    #EventWebSubscriptionNew

    <b>🔅 Событие: Покупка подписки на сайте!</b>

    { hdr-web-user }
    { frg-web-user }

    { hdr-plan }
    { frg-plan-snapshot }

    <blockquote>
    • <b>Сумма</b>: { $final_amount }{ $currency }
    </blockquote>

ntf-event-web-subscription-trial =
    #EventWebTrial

    <b>🔅 Событие: Пробная подписка на сайте!</b>

    { hdr-web-user }
    { frg-web-user }

    { hdr-plan }
    { frg-plan-snapshot }

ntf-event-cancel-survey-prompt =
    <b>😕 Оплата не прошла</b>

    Подскажите, что помешало? Один тап — и мы это исправим.

ntf-event-cancel-survey-other =
    #EventCancelSurveyOther

    <b>🔅 Событие: Отзыв об отмене оплаты («Другое»)!</b>

    { hdr-user }
    { frg-user-info }

    <blockquote>
    • <b>Платежная система</b>: { $gateway }
    • <b>Комментарий</b>: { $text }
    </blockquote>

ntf-source-survey-prompt =
    <b>Как вы о нас узнали?</b>

    Один тап — так мы поймём, где рассказывать о Compono.

ntf-dedicated-ip-offer = 🎉 Тариф Ультра активирован! Выберите страну для вашего выделенного IP:

ntf-dedicated-ip-pick = 🌐 Выберите страну для вашего выделенного IP:

ntf-dedicated-ip-accepted = Принято! Подключим ваш выделенный IP в течение 24 часов и пришлём сообщение, когда он заработает.

ntf-dedicated-ip-current =
    🌐 <b>Выделенный IP:</b> { $country ->
        [LT] 🇱🇹 Литва
        [SE] 🇸🇪 Швеция
        *[NL] 🇳🇱 Нидерланды
    }

    Он работает на сервере «{ $country ->
        [LT] 🇱🇹 Lithuania
        [SE] 🇸🇪 Sweden
        *[NL] 🇳🇱 Netherlands
    } · Выделенный IP» в любом VPN-приложении: он стоит первым в списке серверов. Если его там нет, обновите подписку в приложении. Если мы ещё не написали, что IP подключён, значит подключаем: это занимает до 24 часов.

ntf-event-source-survey =
    #EventSourceSurvey

    <b>🔅 Событие: Источник (ответ)!</b>

    { hdr-user }
    { frg-user-info }

    <b>📍 Ответ:</b> { $answer ->
    [TG_CHANNEL] Telegram-канал или чат
    [FRIEND] Друг или знакомый
    [SEARCH] Поиск (Google, Яндекс)
    [SITE] Сайт или статья
    [VIDEO] YouTube или блогер
    [APP_STORE] Магазин приложений
    *[OTHER] Другое
    }

ntf-event-node-connection-lost =
    #EventNode

    <b>🔅 Событие: Соединение с узлом потеряно!</b>

    { hdr-node }
    { frg-node-info }

ntf-event-node-connection-restored =
    #EventNode

    <b>🔅 Событие: Cоединение с узлом восстановлено!</b>

    { hdr-node }
    { frg-node-info }

ntf-event-node-traffic =
    #EventNode

    <b>🔅 Событие: Узел достиг порога лимита трафика!</b>

    { hdr-node }
    { frg-node-info }

# ntf-event-user-sync =
#     #EventUser

#     <b>🔅 Событие: Синхронизация пользователя!</b>

#     { hdr-user }
#     { frg-user-info }

#     { hdr-subscription }
#     { frg-subscription-details }

# ntf-event-user-deleted =
#     #EventUser

#     <b>🔅 Событие: Пользователь удален из панели!</b>

#     { hdr-user }
#     { frg-user-info }

#     { hdr-subscription }
#     { frg-subscription-details }

ntf-event-user-first-connected =
    #EventUser

    <b>🔅 Событие: Первое подключение пользователя!</b>

    { hdr-user }
    { frg-user-info }

    { hdr-subscription }
    { frg-subscription-details }

ntf-event-user-not-connected =
    <b>👋 Нужна помощь с подключением?</b>

    Мы заметили, что вы еще не подключились к VPN. Это займет пару минут — нажмите кнопку ниже, и мы проведем вас через все шаги.

    Если возникнут вопросы — обращайтесь в поддержку, мы всегда на связи!

ntf-event-setup-reminder-24h =
    <b>👋 VPN ещё не подключён</b>

    Вы взяли пробный период, но так и не подключились. Это быстро: откройте страницу подключения и пройдите три шага.

    Не получается? Напишите в поддержку, поможем.

ntf-event-setup-checkin =
    <b>Подключилось?</b>

    Вы начали настраивать VPN. Получилось его включить?

ntf-setup-checkin-connected =
    <b>Отлично, рады, что всё работает! 🎉</b>

    Пробный период скоро закончится. Чтобы VPN не отключился, оформите подписку на 30 дней.

ntf-setup-checkin-not-connected =
    <b>Давайте разберёмся</b>

    Попробуйте по порядку:
    1. В списке серверов переключитесь между «Белый список» и «Direct» — у разных операторов работает разное.
    2. Обновите подписку в приложении.
    3. Попробуйте другое приложение — ссылки есть на странице подключения.

    Не помогло? Напишите в поддержку, мы на связи.

ntf-event-user-expiring =
    { $is_trial ->
    [0]
    <b>⚠️ Внимание! Ваша подписка закончится через { unit-day }.</b>

    Продлите ее заранее, чтобы не терять доступ к сервису! 
    *[1]
    <b>⚠️ Внимание! Ваш пробный период закончится через { unit-day }.</b>

    Оформите подписку, чтобы не терять доступ к сервису!
    }

ntf-event-user-expired =
    <b>⛔ Внимание! Доступ приостановлен — VPN не работает.</b>

    { $is_trial ->
    [0] Ваша подписка истекла, продлите ее, чтобы продолжить пользоваться VPN!
    *[1]
    Ваш бесплатный пробный период закончился. Оформите подписку, чтобы продолжить пользоваться сервисом!
    }

ntf-event-user-expired-offer =
    <b>⛔ Пробный период закончился — VPN не работает.</b>

    🎁 Дарим скидку 30% на первый месяц подписки. Предложение одноразовое, дальше цена обычная.

ntf-event-user-expired-ago =
    <b>⛔ Внимание! Доступ приостановлен — VPN не работает.</b>

    { $is_trial ->
    [0] Ваша подписка истекла { unit-day } назад, продлите ее, чтобы продолжить пользоваться сервисом!
    *[1] Ваш бесплатный пробный период закончился { unit-day } назад. Оформите подписку, чтобы продолжить пользоваться сервисом!
    }

ntf-event-user-limited =
    <b>⛔ Внимание! Доступ приостановлен — VPN не работает.</b>

    Ваш трафик израсходован. { $is_trial ->
    [0] { $traffic_strategy ->
        [NO_RESET] Продлите подписку, чтобы сбросить трафик и продолжить пользоваться сервисом!
        *[RESET] Трафик будет восстановлен через { $reset_time }. Вы также можете продлить подписку, чтобы сбросить трафик.
        }
    *[1] { $traffic_strategy ->
        [NO_RESET] Оформите подписку, чтобы продолжить пользоваться сервисом!
        *[RESET] Трафик будет восстановлен через { $reset_time }. Вы также можете оформить подписку, чтобы пользоваться сервисом без ограничений.
        }
    }

ntf-event-user-hwid-added =
    #EventUserHwid

    <b>🔅 Событие: Пользователь добавил новое устройство!</b>

    { hdr-user }
    { frg-user-info }

    { hdr-hwid }
    { frg-user-hwid }

ntf-event-user-hwid-deleted =
    #EventUserHwid

    <b>🔅 Событие: Пользователь удалил устройство!</b>

    { hdr-user }
    { frg-user-info }

    { hdr-hwid }
    { frg-user-hwid }

ntf-event-user-referral-attached =
    <b>🎉 Вы пригласили друга!</b>
    
    <blockquote>
    Пользователь <b>{ $name }</b> присоединился по вашей пригласительной ссылке! Если он оплатит 3 месяца или год, вы получите увеличенную награду.
    </blockquote>

ntf-event-user-referral-invitee-reward =
    <b>🎁 Вам доступна скидка по приглашению!</b>

    <blockquote>
    На первую оплату автоматически применится скидка <b>{ $discount }%</b>.
    </blockquote>

ntf-event-user-loyalty-reward =
    <b>Спасибо, что вы с Compono VPN с самого начала.</b>

    <blockquote>
    Мы добавили к вашей активной подписке <b>{ $days } дней</b> и закрепили
    <b>{ $discount }% персональную скидку</b> на будущие оплаты.
    </blockquote>

ntf-event-user-referral-reward =
    <b>💰 Вам начислена награда!</b>
    
    <blockquote>
    Пользователь <b>{ $name }</b> совершил платеж. Вы получили <b>{ $value } { $reward_type ->
    [POINTS] { $value -> 
        [one] балл
        [few] балла
        *[more] баллов 
        }
    [EXTRA_DAYS] доп. { $value -> 
        [one] день
        [few] дня
        *[more] дней
        }
    *[OTHER] { $reward_type }
    }</b> к вашей подписке!
    </blockquote>

ntf-event-user-referral-reward-subscription =
    <b>🎉 Вам открыли доступ за приглашение!</b>

    <blockquote>
    Пользователь <b>{ $name }</b> совершил платеж, и мы выдали вам подписку на <b>{ $value } { $value ->
        [one] день
        [few] дня
        *[more] дней
        }</b> — своя подписка для этого не нужна.
    </blockquote>

    <i>Нажмите кнопку ниже, чтобы подключиться.</i>

ntf-event-user-referral-reward-error =
    <b>❌ Не получилось выдать награду!</b>
    
    <blockquote>
    Пользователь <b>{ $name }</b> совершил платеж, но мы пока не смогли выдать вам {$value} { $value ->
            [one] доп. день
            [few] доп. дня
            *[more] доп. дней
        }.
    
    <i>Награда сохранена — мы начислим её автоматически, как только это станет возможно.</i>
    </blockquote>

ntf-event-user-referral-reward-banked =
    <b>💰 Отложенная награда начислена!</b>

    <blockquote>
    Теперь, когда у вас есть активная подписка, мы добавили к ней <b>{ $value } { $value ->
        [one] доп. день
        [few] доп. дня
        *[more] доп. дней
        }</b> из ранее заработанной реферальной награды!
    </blockquote>


# Notifications
ntf-command-paysupport = 💸 <b>Чтобы запросить возврат, обратитесь в нашу службу поддержки.</b>
ntf-command-help = 🆘 <b>Нажмите кнопку ниже, чтобы связаться с поддержкой. Мы поможем решить вашу проблему.</b>
ntf-channel-join-required = ❇️ Подпишитесь на наш канал и получайте <b>бесплатные дни, акции и новости</b>! После подписки нажмите кнопку «Подтвердить».
ntf-channel-join-required-left = ⚠️ Вы отписались от нашего канала! Подпишитесь, чтобы иметь возможность пользоваться ботом.
ntf-channel-incentive = ❇️ Подпишитесь на наш канал и получите дополнительную скидку <b>{ $percent }%</b> на оплату VPN. Скидка применяется автоматически, пока вы подписаны на канал.
ntf-rules-accept-required = ⚠️ <b>Перед использованием сервиса, пожалуйста, ознакомьтесь и примите <a href="{ $url }">Условия использования</a> сервиса.</b>

ntf-double-click-confirm = <i>⚠️ Нажмите еще раз, чтобы подтвердить действие.</i>
ntf-channel-join-error = <i>⚠️ Мы не видим вашу подписку на канал. Проверьте, что вы подписались, и попробуйте еще раз.</i>
ntf-throttling-many-requests = <i>⚠️ Вы отправляете слишком много запросов, пожалуйста, подождите немного.</i>
ntf-squads-empty = <i>⚠️ Сквады не найдены. Проверьте их наличие в панели.</i>
ntf-invite-withdraw-points-error = ❌ У вас недостаточно баллов для выполнения обмена.

ntf-connect-not-available =
    ⚠️ { $status ->
    [LIMITED]
    Вы израсходовали весь доступный объем трафика. { $is_trial ->
    [0] { $traffic_strategy ->
        [NO_RESET] Продлите подписку, чтобы сбросить трафик и продолжить пользоваться сервисом!
        *[RESET] Трафик будет восстановлен через { $reset_time }. Вы также можете продлить подписку, чтобы сбросить трафик.
        }
    *[1] { $traffic_strategy ->
        [NO_RESET] Оформите подписку, чтобы продолжить пользоваться сервисом!
        *[RESET] Трафик будет восстановлен через { $reset_time }. Вы также можете оформить подписку, чтобы пользоваться сервисом без ограничений.
        }
    }
    [EXPIRED]  
    { $is_trial ->
    [0] Срок действия вашей подписки истек. Чтобы продолжить пользоваться сервисом, продлите подписку или оформите новую.
    *[1] Ваш бесплатный пробный период закончился. Оформите подписку, чтобы продолжить пользоваться сервисом!
    }
    *[OTHER] Произошла ошибка при проверке статуса или ваша подписка была отключена. Обратитесь в поддержку.
    }

ntf-user-not-found = <i>❌ Пользователь не найден.</i>
ntf-user-transactions-empty = <i>❌ Список транзакций пуст.</i>
ntf-user-subscription-empty = <i>❌ Текущая подписка не найдена.</i>
ntf-user-plans-empty = <i>❌ Нет доступных планов для выдачи.</i>
ntf-user-devices-empty = <i>❌ Список устройств пуст.</i>
ntf-user-invalid-number = <i>❌ Некорректное число.</i>
ntf-user-allowed-plans-empty = <i>❌ Нет доступных планов для предоставления доступа.</i>
ntf-user-message-success = <i>✅ Сообщение успешно отправлено.</i>
ntf-user-message-not-sent = <i>❌ Не удалось отправить сообщение.</i>
ntf-user-sync-already = <i>✅ Данные подписки совпадают.</i>
ntf-user-sync-missing-data = <i>⚠️ Синхронизация невозможна. Данные подписки отсутствуют и на панели, и в боте.</i>
ntf-user-sync-success = <i>✅ Синхронизация подписки выполнена.</i>

ntf-user-invalid-expire-time = <i>❌ Невозможно { $operation ->
    [ADD] продлить подписку на указанное количество дней
    *[SUB] уменьшить срок подписки на указанное количество дней
    }.</i>

ntf-user-invalid-points = <i>❌ Невозможно { $operation ->
    [ADD] добавить указанное количество баллов
    *[SUB] отнять указанное количество баллов
    }.</i>

ntf-referral-invalid-reward = <i>❌ Некорректное значение.</i>

ntf-access-denied = <i>🚧 Бот в режиме обслуживания, попробуйте позже.</i>
ntf-access-denied-registration = <i>❌ Регистрация новых пользователей отключена.</i>
ntf-access-denied-only-invited = <i>❌ Регистрация новых пользователей доступна только через приглашение другим пользователем.</i>
ntf-access-denied-purchasing = <i>🚧 Бот в режиме обслуживания, Вам придет уведомление когда бот снова будет доступен.</i>
ntf-access-allowed = <i>❇️ Весь функционал бота снова доступен, спасибо за ожидание.</i>
ntf-access-id-saved = <i>✅ ID канала/группы успешно обновлен.</i>
ntf-access-link-saved = <i>✅ Ссылка на канал/группу успешно обновлена.</i>
ntf-access-channel-invalid = <i>❌ Некорректная ссылка или ID канала/группы.</i>

ntf-plan-invalid-name = <i>❌ Некорректное имя.</i>
ntf-plan-invalid-description = <i>❌ Некорректное описание.</i>
ntf-plan-invalid-tag = <i>❌ Некорректный тег.</i>
ntf-plan-invalid-number = <i>❌ Некорректное число.</i>
ntf-plan-trial-once-duration = <i>❌ Пробный план может иметь только одну длительность.</i>
ntf-plan-trial-already-exists = <i>❌ Пробный план уже существует.</i>
ntf-plan-duration-already-exists = <i>❌ Такая длительность уже существует.</i>
ntf-plan-duration-last = <i>❌ Нельзя удалить последнюю длительность.</i>
ntf-plan-save-error = <i>❌ Ошибка сохранения плана.</i>
ntf-plan-name-already-exists = <i>❌ План с таким именем уже существует.</i>
ntf-plan-invalid-user-id = <i>❌ Некорректный ID пользователя.</i>
ntf-plan-no-user-found = <i>❌ Пользователь не найден.</i>
ntf-plan-user-already-allowed = <i>❌ Пользователь уже добавлен в список разрешенных.</i>
ntf-plan-confirm-delete = <i>⚠️ Нажмите еще раз, чтобы удалить.</i>
ntf-plan-updated-success = <i>✅ План успешно обновлен.</i>
ntf-plan-created-success = <i>✅ План успешно создан.</i>
ntf-plan-deleted-success = <i>✅ План успешно удален.</i>
ntf-plan-internal-squads-empty = <i>❌ Выберите хотя бы один внутренний сквад.</i>

ntf-gateway-not-configured = <i>❌ Платежный шлюз не настроен.</i>
ntf-gateway-not-configurable = <i>❌ Платежный шлюз не имеет настроек.</i>
ntf-gateway-field-wrong-value = <i>❌ Некорректное значение.</i>
ntf-gateway-test-payment-created = <i>✅ <a href="{ $url }">Тестовый платеж</a> успешно создан.</i>
ntf-gateway-test-payment-error = <i>❌ Произошла ошибка при создании тестового платежа.</i>
ntf-gateway-test-payment-confirmed = <i>✅ Тестовый платеж успешно обработан.</i>

ntf-subscription-plans-not-available = <i>❌ Нет доступных планов.</i>
ntf-subscription-gateways-not-available = <i>❌ Нет доступных платежных систем.</i>
ntf-subscription-renew-plan-unavailable = <i>❌ Ваш план устарел и не доступен для продления.</i>
ntf-subscription-payment-creation-failed = <i>❌ Произошла ошибка при создании платежа, попробуйте позже.</i>

ntf-proxy-already-included = <i>🎁 Личный прокси уже входит в вашу подписку Compono VPN — покупать его не нужно.</i>

ntf-broadcast-list-empty = <i>❌ Список рассылок пуст.</i>
ntf-broadcast-audience-not-available = <i>❌ Нет доступных пользователей для выбранной аудитории.</i>
ntf-broadcast-audience-not-active = <i>❌ Нет пользователей у которых есть АКТИВНАЯ подписка с данным планом.</i>
ntf-broadcast-plans-not-available = <i>❌ Нет доступных планов.</i>
ntf-broadcast-empty-content = <i>❌ Контент пустой.</i>
ntf-broadcast-wrong-content = <i>❌ Некорректный контент.</i>
ntf-broadcast-content-saved = <i>✅ Контент сообщения успешно сохранен.</i>
ntf-broadcast-preview = { $content }
ntf-broadcast-not-cancelable = <i>❌ Рассылка не может быть отменена.</i>
ntf-broadcast-canceled = <i>✅ Рассылка успешно отменена.</i>
ntf-broadcast-deleting = <i>⚠️ Идет удаление всех отправленных сообщений.</i>
ntf-broadcast-already-deleted = <i>❌ Рассылка находится в процессе удаления или уже удалена.</i>

ntf-broadcast-deleted-success =
    ✅ Рассылка <code>{ $task_id }</code> успешно удалена.

    <blockquote>
    • <b>Всего сообщений</b>: { $total_count }
    • <b>Успешно удалено</b>: { $deleted_count }
    • <b>Не удалось удалить</b>: { $failed_count }
    </blockquote>

ntf-trial-auto-assigned =
    <b>✅ Пробная подписка успешно получена!</b>

    Чтобы начать пользоваться нашим сервисом, нажмите кнопку ниже и следуйте инструкциям!

ntf-trial-unavailable = <i>❌ Пробная подписка временно недоступна.</i>

ntf-trial-already-used = <i>❌ Вы уже использовали пробную подписку.</i>

ntf-importer-not-file = <i>⚠️ Отправьте базу данных в виде файла.</i>
ntf-importer-db-invalid = <i>❌ Этот файл не может быть импортирован.</i>
ntf-importer-db-failed = <i>❌ Ошибка при импорте базы данных.</i>
ntf-importer-exported-users-empty =  <i>❌ Список пользователей в базе данных пуст.</i>
ntf-importer-internal-squads-empty = <i>❌ Выберите хотя бы один внутренний сквад.</i>
ntf-importer-import-started = <i>✅ Импорт пользователей запущен, ожидайте...</i>
ntf-importer-sync-started = <i>✅ Синхронизация пользователей запущена, ожидайте...</i>
ntf-importer-users-not-found = <i>❌ Не удалось найти пользователей для синхронизации.</i>
ntf-importer-not-support = <i>⚠️ Импорт всех данных из 3xui-shop временно недоступен. Вы можете воспользоваться импортом из панели 3X-UI!</i>
ntf-importer-sync-already-running = <i>⚠️ Синхронизация пользователей уже была запущена, ожидайте...</i>

ntf-promocode-created = <i>✅ Промокод <code>{ $code }</code> успешно создан.</i>
ntf-promocode-updated = <i>✅ Промокод <code>{ $code }</code> успешно обновлен.</i>
ntf-promocode-deleted = <i>✅ Промокод успешно удален.</i>
ntf-promocode-not-found = <i>❌ Промокод не найден.</i>
ntf-promocode-invalid-code = <i>❌ Некорректный код промокода.</i>
ntf-promocode-invalid-reward = <i>❌ Некорректное значение награды (1-100).</i>
ntf-promocode-invalid-lifetime = <i>❌ Некорректное значение срока действия.</i>
ntf-promocode-list-empty = <i>❌ Список промокодов пуст.</i>

ntf-promocode-activated = <i>✅ Промокод <code>{ $code }</code> успешно активирован!</i>
ntf-promocode-inactive = <i>❌ Промокод неактивен.</i>
ntf-promocode-expired = <i>❌ Срок действия промокода истек.</i>
ntf-promocode-depleted = <i>❌ Промокод исчерпан.</i>
ntf-promocode-already-activated = <i>❌ Вы уже активировали этот промокод.</i>
ntf-promocode-not-available = <i>❌ Промокод недоступен для вас.</i>
ntf-promocode-type-not-supported = <i>❌ Тип награды пока не поддерживается.</i>
ntf-promocode-no-subscription = <i>❌ У вас нет активной подписки для применения промокода.</i>
ntf-promocode-invalid-max-activations = <i>❌ Некорректное значение лимита активаций (-1 = без ограничения, или >= 1).</i>
ntf-promocode-invalid-max-days = <i>❌ Некорректное значение. Введите -1 (без ограничения) или число дней (1-3650).</i>
ntf-promocode-invalid-allowed = <i>❌ Некорректные ID пользователей. Введите Telegram ID через запятую.</i>
ntf-promocode-already-has-subscription = <i>❌ У вас уже есть активная подписка.</i>
ntf-promocode-activation-failed = <i>❌ Не удалось активировать промокод. Попробуйте позже.</i>

ntf-event-promocode-activated =
    #EventPromocodeActivated

    <b>🔅 Событие: Активация промокода!</b>

    { hdr-user }
    { frg-user-info }

    <blockquote>
    • <b>Промокод</b>: <code>{ $code }</code>
    • <b>Тип</b>: { $reward_type }
    • <b>Награда</b>: { $reward }
    </blockquote>

ntf-payment-nudge =
    <b>Оплата не завершена</b>

    { $stars ->
    [1] Заказ «{ $plan }» на { $price } ещё ждёт вас. Нажмите кнопку ниже, чтобы оплатить звёздами Telegram.
    *[0] Заказ «{ $plan }» на { $price } ещё ждёт вас. Вернитесь к той же оплате или выберите другой способ — если страница банка зависла, обычно помогает другой.
    }

ntf-crypto-underpaid =
    <b>⏳ Пришла не вся сумма</b>

    Получили { $received } из { $expected } { $token }, не хватает { $missing } { $token }.

    Откройте ту же страницу оплаты и отправьте остаток в сети { $network }. Подписка включится сама, когда придёт вся сумма.

ntf-crypto-expired =
    <b>⌛ Время оплаты вышло</b>

    Перевод на { $expected } { $token } не поступил, подписка не изменилась.

    Если вы уже отправили деньги, не платите второй раз: мы проверим перевод вручную, когда он дойдёт. Если нет, начните оплату заново.

ntf-crypto-expired-underpaid =
    <b>⚠️ Оплата закрылась, пришла не вся сумма</b>

    Получили { $received } из { $expected } { $token }, подписка не включилась.

    Напишите нам, и мы разберёмся с этим платежом.

ntf-crypto-late =
    <b>🔎 Перевод дошёл после закрытия оплаты</b>

    Получили оплату на { $expected } $, но страница оплаты уже закрылась, поэтому подписка не включилась. Мы проверим перевод вручную.

    Напишите нам, если подписка вам ещё нужна.

ntf-crypto-needs-review =
    <b>🔎 Платёж получен, но тариф не изменился</b>

    Оплата на { $expected } $ пришла, когда у вас уже был другой тариф. Мы ничего не меняли и проверим платёж вручную.

    Напишите нам, какой тариф вам нужен.

ntf-outage-down =
    <b>⚠️ { $count ->
    [1] Сервер { $servers } временно не работает
    *[other] Временно не работают серверы: { $servers }
    }</b>

    Мы уже чиним. Пока выберите в приложении другой сервер: { $alternatives }.

    Напишем, когда всё заработает.

ntf-outage-up =
    <b>✅ { $count ->
    [1] Сервер { $servers } снова работает
    *[other] Снова работают серверы: { $servers }
    }</b>

    Можно подключаться. Спасибо за терпение!

ntf-outage-offer-down =
    <b>Сбой длится { $minutes } мин. Отправить это клиентам с активной подпиской?</b>

    { ntf-outage-down }

ntf-outage-offer-up =
    <b>Всё работает уже 5 минут. Отправить это тем, кто получил сообщение о сбое?</b>

    { ntf-outage-up }

ntf-outage-all-down =
    <b>🔴 Не работает ни один сервер: { $servers }</b>

    Переключаться клиентам некуда, поэтому сообщение им не предлагаю.

ntf-outage-changed = <i>Сообщение не отправлено: пока вы решали, состояние серверов изменилось. Если сбой продолжится, пришлю новый текст.</i>
ntf-outage-report = Сообщение о серверах получили { $delivered } из { $total } клиентов.
ntf-outage-answer-send = Отправляю в течение минуты.
ntf-outage-answer-skip = Хорошо, не отправляю.
ntf-outage-answer-late = Уже неактуально, ничего не отправлено.
ntf-outage-answer-decided = Решение уже принято раньше.

ntf-dead-server-hidden =
    <b>🔴 { $server }: { $real ->
    [1] сервер убран из списка
    *[0] пробный режим, я бы убрал сервер из списка
    }</b>

    Не работает 30 минут, панель его тоже не видит. Верну в список после 10 минут нормальной работы.

ntf-dead-server-hidden-by-hand =
    <b>🔴 { $server }: { $real ->
    [1] сервер снова убран из списка
    *[0] пробный режим, я бы снова убрал сервер из списка
    }</b>

    Это второй раз за сутки, поэтому сам я его не верну. Включите его хосты в панели, когда всё проверите.

ntf-dead-server-back =
    <b>✅ { $server }: { $real ->
    [1] сервер снова в списке
    *[0] пробный режим, я бы вернул сервер в список
    }</b>

    Работает нормально уже 10 минут.

ntf-dead-server-second =
    <b>🔴 { $server } не работает 30 минут, но из списка я его не убираю</b>

    Есть проблемы ещё с одним сервером. Больше одного сервера я сам не убираю, нужен человек.

ntf-dead-server-stuck =
    <b>🔴 { $server }: панель уже 5 минут не меняет часть хостов</b>

    Пробую дальше каждую минуту. Проверьте хосты этого сервера в панели.

ntf-dead-server-still =
    <b>⏳ { $server }: { $real ->
    [1] сервер всё ещё убран из списка
    *[0] пробный режим, сервер был бы всё ещё убран из списка
    }</b>

    Прошли сутки. Проверьте сервер и его хосты в панели.

# The owner approved these four texts word by word on 2026-12-27 (COM-225). Changed text needs a new yes.
ntf-price-channel-first =
    <b>С 1 февраля Compono подорожает</b>

    Новые цены за месяц:
    • Старт: 119 → 159 ₽
    • Про: 239 → 329 ₽
    • Макс: 399 → 549 ₽
    • Ультра: 799 → 1099 ₽

    До 31 января включительно можно купить или продлить подписку по сегодняшней цене на 1, 3, 6 или 12 месяцев. Новый срок прибавится к уже оплаченному. Например, год «Старта» сейчас стоит 999 ₽, а с 1 февраля будет стоить 1349 ₽.

    С 1 февраля на «Старте» и «Про» также станет меньше серверов. Если подписка уже оплачена, нынешние серверы останутся у вас до конца оплаченного срока, но не дольше 3 месяцев, а при оплате за один месяц не дольше месяца.

    Продлить: @compono_bot → «Подписка» → «Продлить». Вопросы: @compono_support

ntf-price-channel-last =
    <b>Последняя неделя прежних цен</b>

    С 1 февраля Compono подорожает: «Старт» будет стоить 159 ₽ в месяц вместо 119 ₽, «Про» 329 ₽ вместо 239 ₽, «Макс» 549 ₽ вместо 399 ₽, «Ультра» 1099 ₽ вместо 799 ₽.

    До 31 января включительно подписку можно продлить по прежней цене на срок до года. Новый срок прибавится к оплаченному.

    С 1 февраля на «Старте» и «Про» станет меньше серверов. Если подписка уже оплачена, нынешние серверы останутся у вас до конца оплаченного срока, но не дольше 3 месяцев, а при оплате за один месяц не дольше месяца.

    Продлить: @compono_bot → «Подписка» → «Продлить»

ntf-price-bot-first =
    <b>С 1 февраля ваш тариф подорожает</b>

    «{ $plan }» сейчас стоит { $old } ₽ в месяц, с 1 февраля будет { $new } ₽. Личная скидка, если она у вас есть, сохранится.

    До 31 января включительно подписку можно продлить по сегодняшней цене на 1, 3, 6 или 12 месяцев. Новый срок прибавится к оплаченному: сейчас подписка действует до { $until }.

ntf-price-bot-first-servers =
    { ntf-price-bot-first }

    С 1 февраля на «{ $on_plan }» станет меньше серверов. Нынешние останутся у вас до конца оплаченного срока, но не дольше 3 месяцев, а при оплате за один месяц не дольше месяца.

ntf-price-bot-last =
    <b>Прежняя цена действует до 31 января</b>

    С 1 февраля «{ $plan }» будет стоить { $new } ₽ в месяц вместо { $old } ₽. Сейчас его ещё можно продлить по прежней цене на 1, 3, 6 или 12 месяцев, новый срок прибавится к оплаченному.

# Goes out only with APP_SERVER_NOTICES_ENABLED, which waits for the owner's yes to this text (COM-228).
ntf-servers-fewer =
    { $day } на вашем тарифе { $plan } станет { $count ->
        [3] 3 страны: Финляндия, Швеция и Нидерланды
        *[5] 5 стран: Финляндия, Швеция, Нидерланды, Германия и Литва
    }. Подписка работает до { $until }, как и раньше.

    Все страны есть на тарифе Макс.

ntf-price-report = Сообщение о новых ценах получили { $delivered } из { $total } подписчиков.
ntf-price-report-channel = Сообщение о новых ценах опубликовано в канале.
ntf-price-unsure = Телеграм не подтвердил сообщение о новых ценах в канале. Второй раз бот его не отправит, чтобы не было двух одинаковых.
ntf-price-blocked = Сообщение о новых ценах пока не отправлено: { $reason ->
    [channel] бот не может публиковать в канале
    *[prices] цены в системе оплаты не совпадают с текстом
    }.
ntf-price-late = Сообщение о новых ценах сегодня отправлено не всем: не хватило времени до 21:00.

ntf-recovery-offer =
    <b>🎁 Скидка 30% на первый месяц</b>

    Оплата не получилась — бывает. Дарим скидку 30% на первый месяц: { $stars_only ->
    [1] нажмите кнопку, выберите тариф и оплатите звёздами Telegram.
    *[0] нажмите кнопку и выберите способ оплаты.
    } Предложение одноразовое, дальше цена обычная.
