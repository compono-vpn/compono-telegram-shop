# compono-telegram-shop

Python aiogram 3 + aiogram-dialog 2.6 + dishka bot. Checks before merge (CI runs on pull requests and on push to `main`):
`ruff check src/`, `ruff format --check src/`, `pytest tests/`.

Tests use made-up subscription tokens only (for example `FakeSubToken0001`). A subscription token or short uuid is a
VPN credential: a copied real one gives the subscription away. The GitHub mirror of this repo is public. Until
2026-11-18 `tests/test_menu_getter.py` and `tests/test_subscription_service.py` held the owner's real token (added in
c9cea00, 2026-08-27). It is still in git history and on the GitHub mirror, so only rotating that link removes it.

## Payments in the Telegram bot: any method is allowed (owner, 2026-12-29)

The Compono bot may take any payment: cards, SBP, crypto, Telegram Stars. Per the owner, citing Durov's post of November
2026 (https://x.com/durov/status/2122770783080759740): VPN bots in authoritarian countries are exempt from the
Stars-only rule and can take any payment. Settled by the owner on 2026-12-29; don't ask about it again.

## Rubles back (owner, 2026-11-18): `APP_BOT_RUBLE_PAYMENTS`

`APP_BOT_RUBLE_PAYMENTS` (default `true`, read on every call by `src/services/bot_payments.py`
`ruble_payments_enabled()`) puts the ruble gateways the pre-v0.61.5 bot offered (PLATEGA = «💳 СБП», YOOKASSA, YOOMONEY,
ROBOKASSA, when active BOT/ALL rows) next to Telegram Stars; crypto stays hidden unless switched on (below), TON always. Prices on the plan list,
durations, first screen and proxy offer are in billing's default currency (₽); the method screen shows СБП and Stars
each with its own price; the «Оплата в рублях недоступна» note and its «Написать человеку» button are hidden; the 5-minute
nudge gets «🔄 Другой способ» back; the proxy is sold through Platega when it has a ruble price. Pre-checkout and
`successful_payment` still accept Stars only (`is_stars_gateway`). With the flag `false` the bot behaves exactly like
v0.61.5 (section below). Unit tests run Stars-only unless marked `@pytest.mark.rubles` (`tests/conftest.py`);
`tests/test_ruble_payments.py` and `tests/e2e/test_rubles_e2e.py` cover the ruble mode.

Plan, duration, method and confirm screens: see "First screen and banners".

## First screen and banners (owner, 2026-12-31)

The owner chose "Offer on the first screen": little text, yellow banners, the price and the buy button on the start
screen, three taps to payment. `src/bot/menu_card.py` picks the banner and the main button from the subscription state:
trial offer, month offer (`routers/subscription/month_offer.py`, goes straight to the payment method), connect, renew.
Whoever has not connected yet gets connecting first and the offer second; in the last three paid days and after them
renewing comes first; out of traffic, changing the plan does, because renewing does not reset traffic. «Подписка», the
profile, the proxy, the iPhone app and the legal links are under «Ещё» (`MainMenu.INFO`). At most two buttons in a row:
Telegram cuts a third one on a phone.
«Подключить ещё устройство» shows a QR code and the link, never opens `/connect/<token>` by itself: on Apple devices that
link belongs to the Compono app, so it would open the app on the same device. «Инструкция» and the guide in help use
`/guide/<token>`, the same page at an address the app does not take.

The owner approved the wording of every menu on 2026-12-31. The words of banners, plans, periods and the mini app are in
`assets/translations/ru/menu.ftl`, never in Python: `t("key", ...)` from `src/core/i18n/texts.py` reads them where no
translator is at hand, and `banner("name", ...)` turns `card-name` (`small line | big word | line below`) into a `Card`.
A new character needs the fonts below.

Languages: `APP_LOCALES` lists what is offered (ru, en, uk, uz, kk have every customer text; `tests/test_languages.py`
fails when one is missing or a banner cannot be drawn). A text without a translation falls back to Russian, which is on
purpose for admin texts and for the price, outage and server broadcasts. The language is chosen once, at first contact
(`choose_language`), and changed only by the customer: «Ещё» → «Язык», or the one button on the first screen. The
database default is `EN`, so a chosen English is stored as `EN-US` and a plain `EN` reads as
Russian; versions before the languages cannot load `EN-US`, so go back with `APP_LOCALES=ru`, not with an old image. Code that writes
to a customer outside an update wraps `t()` in `speaking(user.language)`. Server names in the VPN app are Russian for
everyone, so texts keep them. `bot_user_languages_total{telegram,shown}` counts languages, never who has which.

A banner is a `Card` or `TableCard` (`src/bot/banner_card.py`): Pillow writes the customer's own price and days on the
art in `src/bot/banner_art/`, one PNG per content in the temp directory. The art comes from HTML
(`docs/banners/base.html`, `render.js`); the fonts are a subset of Inter, so a new character has to be added to them.
With `BOT_USE_BANNERS=false`, or when drawing fails, `CardText` sends the same words as text. One blue button per
screen, for the next step; the others keep the default style.

`src/bot/screen_views.py` counts the way to payment: metric `bot_screen_views_total{screen,audience}` and the log line
`Saw screen '<menu|plans|duration|payment_method|confirm>' as '<none|trial|trial_ended|paid|paid_ended>'`. The tap on
the payment link itself is a URL button, so the bot never sees it.
Tests: `tests/test_banner_card.py`, `test_menu_getter.py`, `test_menu_dialog.py`, `test_plans_prices.py`.

## Mini app (`miniapp/`, `src/api/mini_app/`): `APP_MINI_APP_FOR`, `NOBODY` by default

React app (Vite, Tailwind, Base UI) served by the bot itself under `/api/v1/app/`, so the existing ingress reaches it and
it shares prices, experiments, payment creation and reminders with the dialogs. `ADMINS` puts the chat menu button only
into the `BOT_DEV_ID` chat and answers privileged users only; `EVERYONE` sets it for all chats. Going back from
`EVERYONE` leaves the button in Telegram until it is reset with `setChatMenuButton`.
Every request carries Telegram's signed `initData` (`Authorization: tma ...`, at most 24 hours old); the app never sends a
user id, a price or a purchase type. `checkout.py` hands the bot's own `_create_payment_and_get_data` a stand-in for the
dialog manager. A free order is finished in the bot. The Telegram script is bundled from npm, not loaded from telegram.org.
Screens count as `app_home`, `app_plans`, `app_payment_method`, `app_confirm` in `bot_screen_views_total`.
Work on it: `cd miniapp && npm ci && npm run build` (type check included). Tests: `tests/test_mini_app.py`,
`tests/e2e/test_mini_app_e2e.py`.

## Crypto (COM-232): `APP_BOT_CRYPTO_PAYMENTS`, off by default

`APP_BOT_CRYPTO_PAYMENTS=true` (needs the ruble mode too) offers billing's active BOT/ALL `PLAIDLY` row last in the
method list, priced in USD. `APP_BOT_CRYPTO_ASSETS` lists the coins by id from `src/core/crypto_assets.py` (default
`usdc-sol`; anything but USDC and USDT is dropped). One coin goes straight to the confirm screen, several open the coin
choice. The bot never decides that a crypto payment is paid: billing does, and sends the usual success redirect. Its
`crypto_payment` messages (underpaid, expired, expired_underpaid, needs_review) become the `ntf-crypto-*` texts, whose
wording the owner approves. A crypto payment gets no nudge, no 30% offer and no cancel survey, because a transfer can be
on its way while billing still shows PENDING. Its page is reused for 45 minutes only. Tests: `tests/test_crypto_checkout.py`.

## Stars only (Telegram bot terms 6.2, 2026-11-17; with `APP_BOT_RUBLE_PAYMENTS=false`)

This describes the switch's off position. Its reason, terms 6.2, does not apply to this bot (see "any method is allowed").

The bot sells only for Telegram Stars. It never shows or links a ruble, card, SBP, crypto or website payment.
`src/services/bot_payments.py` `bot_gateways()` keeps only active BOT/ALL TELEGRAM_STARS rows, whatever else billing
returns. `_create_payment_and_get_data` refuses any other gateway. Prices are read in XTR, not billing's
`default_currency`. The proxy is bought with a Stars invoice. The widget plan card is off. Ruble payers see
«Оплата в рублях сейчас недоступна… напишите в @compono_support». A human there answers with
`docs/SUPPORT-RUBLE-PAYMENTS.md`. In this mode a bot screen never shows a ruble gateway, a ₽ price or a website-payment link;
`tests/test_stars_only.py` lints the user-facing texts. Details and test evidence: `docs/TESTING-stars-only.md`.

Paying a Stars invoice (`src/bot/routers/extra/payment.py`): `pre_checkout_query` says ok only for this user's PENDING
Stars payment in billing. `successful_payment` (the stars are already taken) calls billing `/payment/handle-free` up to
3 times (waits 1 s, 3 s). handle-free completes nothing itself: it only queues a Kafka event and billing's consumer moves
the payment from PENDING to COMPLETED a moment later, so the bot then reads the payment until it leaves PENDING (about
20 s). COMPLETED: done. CANCELED (billing's 30-minute timeout won the race): the bot refunds the stars with
`refundStarPayment` and tells the user. Anything else (still PENDING after the wait, not found, REFUNDED, billing
unreachable): the handler raises, so `#EventError` (with the payment id and the charge id) reaches the admins and nothing
is refunded; check that the payment completes, or complete it by hand (`/payment/handle-free` with the payment id). Never
refund on a PENDING read: that gave every buyer the stars back and the subscription (found in QA, 2026-11-18).
One charge per payment: the first charge id is kept in Redis `stars_charge:<payment id>` (7 days). Pre-checkout refuses
an invoice that was already charged (the user paying again while billing's Kafka consumer is slow), and a second charge
that still gets through is refunded; a redelivered update has the same charge id. «Получить бесплатно» calls
handle-free only after billing confirms the payment is this user's, PENDING and 0 stars (aiogram-dialog runs a hidden
button's handler too). Shutdown waits up to 20 s for updates in progress (`SHUTDOWN_DRAIN_SECONDS` in
`src/api/endpoints/telegram.py`) because the webhook already answered Telegram 200 for them.
A `successful_payment` message skips the gate middlewares (throttling, access mode, rules, channel:
`__lets_payments_through__` in `src/bot/middlewares/base.py`); the 0.5 s throttle used to drop it silently. The charge
record lives in `src/services/stars_charges.py`; the 5-minute nudge and the 15-minute 30% offer skip a payment that has
one, so a user whose payment billing has not completed yet is never asked to pay again. `UserMiddleware` loads the user
from billing (a PUT on every update) before any handler runs; for a `successful_payment` it retries that load (1 s, 3 s),
and if billing stays down the #EventError names the payment and the charge id. Every refund goes through `_refund`:
if Telegram refuses it, the #EventError names the payment, the charge and the user (refund it by hand). If billing is
still completing the payment after the wait, the user is told the payment arrived and not to pay again.
`src/services/stars_reconciler.py` (taskiq, every 10 minutes) compares `getStarTransactions` with billing for charges
between 5 minutes and 6 days old: PENDING is completed with handle-free, CANCELED and second charges are refunded and
the user told, a refund made in Telegram is sent to billing's `/payments/refund` (which cuts the access), anything else
is one #EventError a day per charge. Charges older than its first run (Redis `stars_reconcile_since`) are never touched. A refund Telegram refuses is tried again on the next run. DEV users are skipped.
When Telegram asks it to slow down, it waits as told (twice a run, up to a minute each); after a longer or third wait the next run reads the ledger, and only an hour without a read (Redis `stars_reconcile_checked`) is an #EventError.
Every invoice amount is read from the billing transaction (`recorded_pricing`), never from `/pricing/calculate`.
The confirm screen offers only the payment made for the current choice: a payment creation first forgets the shown
payment (a failure used to leave the previous choice's invoice behind a new choice's text), and a payment cached for the
same plan, purchase type, duration and method is reused only while billing says PENDING (a cancelled one used to be
offered again and again; a key without plan and purchase type sold a Макс change under «Старт, продление»).
Pre-checkout also refuses a NEW payment once the user's current subscription was created after it (a trial taken or
another order bought since): billing's `PurchaseSubscription` skips such a NEW purchase, so the stars would buy nothing.
Never trust an id from callback data: aiogram-dialog `Select` passes any item id, so every checkout entry (plan list,
«Другой способ» reminder, 30% offer) takes the plan only from `/plans/available` (`offered_plan` in
`src/services/bot_payments.py`; billing's payment creation would sell the trial, the proxy or a hidden plan by id), and
the admin dialogs check the role themselves (`PrivilegedFilter` on their routers, `goto`, `on_open_dashboard`).

## E2E against a fake Telegram (tgmock, 2026-11-17)

`tests/e2e/` runs the real app (uvicorn webhook mode, aiogram, aiogram-dialog, dishka, Redis) against tgmock's fake
Bot API (`~/ws/bdtfs/src/compono/tgmock`) and an in-memory billing (`tests/e2e/fake_billing.py`) seeded with real
stage plans and gateways (`tests/e2e/fixtures/billing_stage.json`, gateway settings removed). Updates are POSTed to
the bot's webhook exactly like Telegram does; `FailingTelegram.failures[method] = (400, "...")` makes the fake API
refuse a method. Covered: /start main menu, Подписка → plans → durations → payment methods with prices, Подключиться
→ «Просто дай ссылку» for a paid user, and the stale-callback fix below. Skipped unless enabled (CI has neither tgmock
nor redis): `uv pip install -e ../../tgmock` (from the repo root: the path to tgmock), then
`SHOP_E2E=1 SHOP_E2E_REDIS_SERVER=<redis-server> uv run pytest tests/e2e -v -s`. On this Mac `/usr/local/bin/redis-server`
is an x86 build that does not run, and the default docker context is a remote host, so build redis from source.

## Help menu (COM-230, 2026-12-26): `APP_HELP_MENU_ENABLED`

Default `false`: «Помощь» and `/help` open the support chat as before. With `true` they open `src/bot/routers/help/`: six
topics (VPN does not connect, paid but no plan, cannot pay, link does not open, bought on the website, dedicated IP).
Turn it on only after the owner approved every text in `assets/translations/ru/help.ftl`; a changed text needs a new yes.

- Read-only by design: `src/services/help_checks.py` reads the plan, `list_transactions` and the panel's node list
  (cached 1 minute). It never refunds, extends, blocks or changes a plan. `tests/test_help_menu.py` fails on any other call.
- «Написать человеку» is on every screen and opens the support chat with the topic, plan and check result filled in, never
  the subscription link. `/paysupport` (refunds) always goes to a person.
- A check that fails or takes over 5 s says "could not check", not "all fine". Server state is what the panel sees, not
  whether a Russian network can reach the server.
- Nobody who may have paid is asked to pay again: with a payment that is unapplied, activating (first 5 minutes), pending
  or impossible to check, no screen shows «Выбрать тариф». `NOT_APPLIED` = the plan ends earlier than the last payment
  says, or there is no plan while the stacked payments still cover today; it wins over newer invoices.
- Metric `bot_help_topics_total{topic,result}` (`opened`, `solved`).

## Support inside the bot (COM-235, 2026-12-31): `APP_SUPPORT_DESK_ENABLED`, off by default

Customers write to a person in the bot instead of the owner's Telegram account; the owner answers in
https://ops.bdtfs.com/compono/support/. Off: every «Написать человеку» button opens `BOT_SUPPORT_USERNAME`.

- «Написать человеку» (`src/bot/widgets/support.py`), a notification button (`support:<topic>`) or the link
  `t.me/<bot>?start=support-<topic>` (mini app, website; topics = `SupportTopic`, the same list billing accepts) opens
  the chat: Redis key `support_chat:<telegram_id>`, 7 days, with topic, plan and the result of the help checks.
- While the key exists, text, pictures and PDFs (up to 5 MB) go to billing `POST /support/messages`
  (`src/bot/routers/extra/support.py`). Commands, payments and screens that wait for typed text (promo code, admin
  search) are left alone. A new screen that reads typed text must be added to `expects_text`.
- Old bot versions left a reply keyboard in some chats. The confirmation of a message removes it. A customer who never got
  the removal (`old_keyboard_removed:<telegram_id>`) gets the confirmation even when the ticket already waits for an answer.
- Billing owns the tickets and sends two messages through the notify topic: `support_ticket` (tells the owner, unless
  `BOT_ADMIN_NOTIFICATIONS=false`) and `support_reply` (the answer, sent once per message id; the result goes back to
  billing so ops shows when a customer blocked the bot).
- Ticket texts are personal data: never log them. The subscription link never goes into a ticket.
- `bot_support_messages_total{result}` counts messages and answers.

## Outage notices (COM-231, 2026-12-26): `APP_OUTAGE_NOTICES_ENABLED`, off by default

`src/services/outage_notice.py`, run every minute by `src/infrastructure/taskiq/tasks/outage_notice.py`, reads the node
monitor (`APP_OUTAGE_NOTICES_METRICS_URL`). A server that has been down for 10 minutes opens one incident and the owner
(`BOT_DEV_ID`) gets the exact customer text with "send" and "skip" buttons. **No customer gets anything without that
tap.** 5 minutes after recovery the "works again" text is offered the same way, for those who got the first one only.

The buttons only record a decision in Redis; the next tick sends, after checking that the text is still true (server
still down, suggested servers still up; a server missing from the monitor counts as neither). Ids are noted in Redis
before each send, so a restart continues without repeats. Several outages can be open, each server in one of them.
Recipients: billing's `SUBSCRIBED` audience. The bot's namespace must be allowed into `compono-node-monitor` (argocd
`cluster-baseline`). The owner agreed to the mechanism; the texts `ntf-outage-down` and `ntf-outage-up` need the owner's
yes before the switch goes on, and again after any change. Tests: `tests/test_outage_notice.py`.

## Dead servers (COM-231, 2026-12-27): `APP_DEAD_SERVERS_ENABLED` and `APP_DEAD_SERVERS_ACT`, off by default

`src/services/dead_server.py`, run every minute, reads the same node monitor page. A country's server is dead when its
whitelist route fails and the panel has lost all its nodes, both for 30 minutes. With `ACT` on, its hosts (matched by the
flag in the host name) get `isDisabled` in the panel; without it the owner only gets the message with "trial mode". The
owner agreed on 2026-12-27 to exactly these limits: one server at a time, none while a second route is down, back after 10
healthy minutes (node connected and relays reach its direct address), by hand after the second time in a day. A server
without a measured `<cc>-direct.` address is never hidden. To switch it off, turn `ACT` off first and wait for "back":
with `ENABLED` off nothing restores a hidden server.

The hosts switched off are written to Redis before the change, and only those are switched on again. If Redis loses the
state, nothing brings the server back: the alert `ComponoExitNotListed` (argocd, cluster-monitoring) tells a person then.
Tests: `tests/test_dead_server.py`.

## Price notices (COM-225, 2026-12-27): `APP_PRICE_NOTICES_ENABLED`, off by default

`src/services/price_notice.py`, run every 5 minutes. Four rounds the owner approved with their texts (`ntf-price-*`;
changed text needs a new yes): channel January 11 and 25, bot January 13 and 27, 2027, at 12:00 Moscow, continued until
21:00 after a failure. The texts name prices, so nothing is sent while billing's current and upcoming prices
(`/plans/upcoming-prices`) differ from `TEXT_PRICES`. One message per person and round, one post per round: billing
reminders, kind `PRICE_NOTICE`, key `2027-02/<round>`; the owner's id holds the channel's claims. The first round saves
plan and end date as the answer of `2027-02/bot-first-plan` (billing never releases an answered reminder, so not on the
message's own key); the last one skips whoever has 28 more days or another plan since, or whose subscription was created since then.
The bot must be a channel admin allowed to post. Once a day the worker logs whether prices and channel are ready
("Price notices: next is"). The button opens the list of periods (`gt_purchase_periods`). Remove all of this after
February 1. Tests: `tests/test_price_notice.py`.

## Server notices (COM-228): `APP_SERVER_NOTICES_ENABLED`, off by default

`src/services/server_notice.py`, run every 10 minutes from 12:00 to 21:00 Moscow. Billing's `/server-grace/ending?days=3`
names the people whose old servers end while their subscription goes on; each gets `ntf-servers-fewer` once (billing
reminder, kind `SERVER_NOTICE`, key = the Moscow date). `COUNTRIES` and the text repeat billing's plan texts: change them
together, and changed text needs the owner's new yes. Tests: `tests/test_server_notice.py`.

## TV pairing (COM-202, needs compono-api `feat/tv-pairing` deployed first)

The Android TV app shows a QR code for `t.me/compono_bot?start=tv-<CODE>` (8 Crockford base32
characters, shown on the TV as `K7M4-QX9P`). `on_tv_pair_start_command` (`src/bot/routers/menu/handlers.py`,
registered before the generic `/start`) does **not** claim: it asks «Подключить телевизор? Код … Нажмите,
только если этот код сейчас на экране вашего телевизора.» with «📺 Подключить» (`tvp:<CODE>`) and «Отмена»
(`tvx`), so a stranger cannot pair their TV to a victim's subscription by sending the victim a QR.
`src/bot/routers/extra/tv_pair.py` handles the buttons: `ApiClient.claim_tv_pair` →
`POST {APP_API_URL}/api/v1/internal/tv-pair/claim` `{"code","telegramId"}` with `X-Internal-Secret`.
compono-api checks the subscription (ACTIVE, not expired, trials count, LIMITED does not); the bot never
sees the subscription URL. Results: attached → «Готово…»; 422 → «нужна активная подписка» with a retry
button, sent as a NEW message, then the plan list (the code stays valid for its 10 minutes). Never edit the
tapped message there: the plan list opens with DELETE_AND_SEND and aiogram-dialog deletes the message the
callback came from, retry button included (QA round 1); 404 → «Код устарел»; 409 → «уже
использован»; 429 and errors → alert, buttons kept. A slow claim can outlast Telegram's callback window
("query is too old"): `_answer` then sends the alert text as a chat message and never stops the handler, so the
plan list still opens on 422 (QA round 4). If the user deleted the question while the claim ran, Telegram refuses the edit with "message to edit not
found"; `_edit` then sends the outcome as a new message, because the claim already happened (QA round 5). The same goes for a tap that arrives with an InaccessibleMessage (Bot API 7.0: deleted or too old), where `_edit` sends the outcome with `bot.send_message` (QA round 6). 404/409/422/429 are logged at info, not error. The full
code is never logged (first 2 characters only). Metric `bot_tv_pair_total{result}` (offered, cancelled,
attached, code_not_found, code_already_claimed, no_active_subscription, rate_limited, failed).

Owner defaults (2026-11-18, the owner may change them):
- A valid `tv-<CODE>` payload is attributed to the source `androidtv`: `decode_start_param` returns a version 0
  touch with slot `androidtv` (the code is dropped), so a new user from a TV QR gets `source=androidtv` and the
  attribution `{"ref":"androidtv"}` (no source survey), a returning user gets that as the last touch, and the
  admin card says «Метка → androidtv». A malformed `tv-` payload stays unattributed.
- After a claim the bot says «✅ Готово. Телевизор попросит подтвердить подключение — подтвердите его пультом.»,
  not that the TV connects by itself in a few seconds.
- Trial subscriptions may pair, `LIMITED` may not (checked by compono-api). compono-api PR #3 raised the
  per-IP create limit to 30 codes per 10 minutes.

Routers that take free text sit before `menu.handlers` and see `/start` first. The cancel survey's
«Другое» waits 30 minutes for a free-text answer (`AwaitingCancelSurveyText`); it used to take any message,
so `/start tv-<CODE>` was swallowed (no question, TV never paired) and the full code was stored and sent to
the admin chat. It now ignores commands (text starting with `/`) (QA round 8). Any new free-text capture
must do the same. Tests: `tests/test_tv_pair.py`, e2e `tests/e2e/test_tv_pair_e2e.py` and `tests/e2e/test_tv_pair_qa*_e2e.py` (set
`SHOP_E2E_API_BIN` to a built compono-api to run it against the real API); matrix in
`docs/TESTING-tv-pairing.md`.

## Stale callback answers (2026-11-17)

`answerCallbackQuery` that Telegram refuses with "query is too old and response timeout expired or query ID is
invalid" (the user tapped long ago or the query was already answered) is benign: the handler's work is done.
`src/bot/middlewares/error.py` counts it as `bot_errors_total{error_type="StaleCallbackQuery"}`, logs a warning and
sends no `#EventError` and no main-menu redirect. Any other `TelegramBadRequest` still alerts.

## Lost dialog context (2026-11-07)

Every inline keyboard carries an aiogram-dialog intent id. If its context is gone from Redis (a Redis flush,
a `StartMode.RESET_STACK` from another path, a lost stack) the press raises `UnknownIntent`.
`src/bot/routers/extra/error.py` `on_lost_context` now recovers instead of only showing an error: it answers the
callback, strips the dead keyboard from that message, starts `MainMenu.MAIN` in `RESET_STACK` through
`BgManagerFactory`, and shows `ntf-menu-refreshed` («Меню обновлено»). Only if the restart itself raises does the
user still see `ntf-error-lost-context`. Test: `tests/test_lost_context_recovery.py` (real dispatcher and
aiogram-dialog, fake Bot session).

- FSM keys are `fsm:<bot_id>:<chat>:<user>:aiogd:{stack,context}:...` in Redis db0 with no TTL. Few of them
  (about 10 for the whole user base) means the db was flushed or the contexts were reset, not that they expired.
- Reminders and expiry notices are plain messages (`NotificationService`) and never touch the dialog stack.
  The `redirect_to_*` taskiq tasks and the Kafka `redirect` handler do start dialogs in `RESET_STACK` with
  `DELETE_AND_SEND`; that replaces the old menu on purpose after a payment or trial result.
- The test harness in `tests/test_lost_context_recovery.py` waits in `settle()` until aiogram-dialog's background
  tasks are done, not for a fixed 100 ms: the fixed wait made CI runs 46, 50 and 53 fail now and then (2026-11-18).
  Do not go back to a fixed sleep in tests that use `BgManagerFactory`.

## Telegram unreachable for a moment (2026-11-09)

One TCP reset on connect to `api.telegram.org` used to surface as `#EventError` and, in the 2 h not-connected
reminder task, lose that user's reminder (the task removes the entry from the Redis set before sending).
`src/services/telegram_connect_retry.py` `ConnectRetryMiddleware` is installed on the bot session in `BotProvider`
(bot pods and taskiq worker): a request whose connection never opened (`ClientConnectorError`) is retried after 0.5 s
and 2 s. Timeouts and resets after the request was sent are not retried, because Telegram may already have delivered
the message. If the reminder send still fails with `TelegramNetworkError`, the task puts the entry back for 5 minutes
later (`NOT_CONNECTED_RETRY_DELAY`) and logs a warning instead of raising. Tests: `tests/test_telegram_connect_retry.py`,
`tests/test_notification_delivery_failures.py`. The worker talks to `api.telegram.org` directly, not to the in-cluster
Bot API server.

## Message widgets: connect card, subscription card, plan card (COM-182, 2026-11-09)

Bot API 10.4 message widgets (HTML cards inside a message, private chat only). Behind `APP_WIDGETS_ENABLED`
(default off; on only in stage values). `src/services/widgets.py` `WidgetService` + HTML in `src/services/widget_cards/`.

- "🚀 Подключиться" sends the connect card (one "Подключить" button opening `{website_url}/connect/<token>`, a copy-link
  button, a status pill that turns "подключено" by itself: the card asks the bot `chk` every 15 s while on screen and the
  bot edits `chat_data` once Remnawave shows a device, traffic or a subscription fetch).
- "💳 Подписка" sends the status card (plan, days left, traffic bar; "Продлить" sends the plan card, "Другие действия"
  opens the old Subscription dialog) to a paid subscriber, and the plan card to everyone else.
- Plan card: plan tabs, durations with prices from billing, "Оплатить N ₽" asks the bot `pay:<plan>:<days>`; the bot
  creates the payment (Platega, else the first active ruble BOT gateway; `star:` = Telegram Stars invoice) and answers
  the link, then a second tap opens it (Telegram only allows opening a link on a fresh tap).
- aiogram 3.30 knows nothing of widgets: the methods are local `TelegramMethod` classes, and `widget_query` updates are
  taken out of `update.model_extra` in `src/api/endpoints/telegram.py` and answered before they reach the dispatcher.
  `lifespan.py` adds `widget_query` to `allowed_updates` when the flag is on. Limits: HTML 4 KB after zlib, state 1 KB,
  answer 1 KB, request data 64 bytes; `tests/test_widgets.py` checks them.
- Any failure falls back to the old screens; old Telegram apps show only the caption (`msg-widget-card-caption`).

### TON from the plan card (COM-183, 2026-11-09)

Gateway type and currency `TON` exist in the shop (enums) but are kept out of the old dialog payment screens
(`WIDGET_ONLY_GATEWAYS` in `subscription/getters.py`): only the widget can pay with them. The plan card shows
"Оплатить TON" when billing has an active TON gateway and the user's Telegram has a wallet (`TelegramWidget.wallet`).
Tap → `ton:<plan>:<days>` with the user's wallet → billing creates the payment and returns
`ton://transfer/<address>?amount=<nanotons>&text=<payment id>` → the bot answers a TON Connect transaction (comment cell
built in `src/services/ton.py`, byte-identical to tonsdk) → the widget calls `wallet.sendTransaction(tx, "tp:<id>")` →
the bot gets a `sent_transaction` query and asks billing `POST /payments/ton/confirm` up to 4 times 3 s apart; billing's
own poller finishes the payment if the chain is slower. Stage receiving wallet: Vault `kv/compono-ton-stage-wallet`.

## Payment recovery, offers, survey (COM-190, COM-192, COM-194, 2026-11-15)

- **Nudge (COM-190).** Every payment link made in `_create_payment_and_get_data` is queued by
  `src/services/payment_nudge.py` `schedule_payment_nudge` (Redis zset `pending_payment_nudge`, due +5 min; payment link,
  plan and price in `payment_nudge_data:<id>`). Cron `* * * * *` (`tasks/payment_nudge.py`) sends one persistent message
  «Оплата не завершена» with «Оплатить» (the same link) and «Другой способ» (`pn:<payment id>` →
  `routers/extra/payment_nudge.py` reopens `Subscription.PAYMENT_METHOD` for the same plan and period through
  `checkout_entry.open_checkout`). Sent only while billing says PENDING, never after the user paid something since, only
  for the user's newest payment (`payment_nudge_latest`), once per payment (`payment_nudge_sent`), once per 30 min per
  user (`payment_nudge_user`); a send later than 15 min after its due time is dropped. The old self-deleting 15 minute
  reminder (`ntf-event-cancel-survey-pending`) is gone; the cancel survey itself is unchanged. Widget payments
  (`WidgetService`, flag off in prod) and the proxy purchase are not queued. Metric `bot_payment_nudge_sent_total{gateway}`.
- **Offer (COM-192).** One 30% first-month discount per user, ever, only for users we would lose: (a) trial expired and
  never paid, in the expiry notice (`notify_subscription_expired` → `ntf-event-user-expired-offer`); (b) an abandoned
  payment, 15 min after creation (`process_due_payment_offers`, zset `pending_recovery_offer`, `ntf-recovery-offer`).
  The once-ever guard is the billing claim `user_reminders(kind='RETURN_OFFER', dedup_key='v1')`; paid users are never
  claimed (`services/recovery_offer.py has_paid`: a COMPLETED payment above 0, or an active non-trial subscription). The
  button `ro:<payment id|->` (`routers/extra/recovery_offer.py`) activates billing promocode `RETURN30`
  (PURCHASE_DISCOUNT 30, `purchase_discount_max_days` 30, availability NEW, unlimited activations, no expiry — one row per
  environment, created by hand in `billing.promocodes`) and opens the plan list, or the durations of the abandoned plan.
  Billing applies the discount only to durations up to 30 days and clears it after the first completed purchase, so
  renewals are full price. Nothing is auto-applied and nobody is asked to type a code: the COMPONO30 hints are gone from
  the 1-day notice and the check-in (the COMPONO30 code itself still works if typed). Known edge: the discount stays on a
  user who never buys, and a proxy purchase (plan 5, 30 days) can consume it without clearing it. Metrics
  `bot_recovery_offer_sent_total{source}`, `bot_recovery_offer_accepted_total{source}`.
- **Prices and terms (COM-192).** Plan screen lines: «Старт — 119 ₽/мес · 100 ГБ, 2 устройства» (`plans_getter`, price
  from billing `calculate_price` for 30 days, struck-through old price when discounted). First screen for users who can
  take the trial: «Бесплатный пробник: 2 дня, 5 ГБ, 1 устройство … Дальше VPN от 119 ₽/мес» (`services/first_screen.py`,
  read from the trial plan and the cheapest 30-day price). The trial screen has «💳 Купить подписку» (same
  `on_subscription_plans` purchase flow).
- **Source survey (COM-194).** Asked right after «✅ Оплата прошла успешно!» (`redirect_to_successed_payment_task`),
  not after the trial. Eligibility unchanged (`services/source_survey.py`): no source tag, no referral, account up to 7
  days old, once per user. «Другое» is a one-tap answer; there is no free-text step, so a typed promocode is never taken
  as survey text.

## Ultra dedicated IP (COM-196, 2026-11-16)

Billing plan 38 «👑 Ультра» (tag `ULTRA`, live since 2026-11-16) is Макс plus a personal outgoing IP in Sweden or the
Netherlands (Lithuania is hidden: `OFFERED_DEDICATED_IP_COUNTRIES` in `src/bot/keyboards.py`), set up by hand with
`tools/compono-dedicated-ip.sh add <telegram_id> <SE|NL>`. The shop never matches the plan id, only the tag
(`services/dedicated_ip.py` `is_ultra_tag`). Ultra counts as active only while its billing status is not
EXPIRED/DISABLED/DELETED and `ExpireAt` is in the future.

- **Prompt.** After a paid Ultra payment (Kafka `subscription_success` redirect and the taskiq success task) the bot sends
  «Тариф Ультра активирован! Выберите страну…» with one button per offered country (`dip:SE|NL`), unless a country is
  already saved.
- **Texts name no app.** The IP works on the «🇸🇪 Sweden · Выделенный IP» / «🇳🇱 Netherlands · Выделенный IP» server in any
  VPN client, first in the list (`SERVER_NAMES` / `server_name()` in `src/services/dedicated_ip.py`). Since compono-api
  v0.43.0 (2026-11-23) the API renames that country's «· Белый список» entry to this name and moves it first, for users
  with a row in `identity.compono_dedicated_ips` (written by `tools/compono-dedicated-ip.sh`); everyone else still sees
  «· Белый список». The Direct entry keeps the shared exit IP. After the choice the bot says it will write when the IP
  works; that message is sent by whoever runs the tool. The support DMs for `add` and `verify` name the server too.
- **Storage.** Billing `user_reminders`: kind `DEDICATED_IP`, dedup key `v1`, `answer` = country. First answer wins.
- **Support DM.** Each step is a message from @compono_bot to the @compono_support account (`BOT_SUPPORT_CHAT_ID`,
  default 7504773334; that account has started the bot) with the client, country and the tool command in `<code>`:
  country chosen → `add`; Ultra paid again with a saved country → `verify … || add …`; billing `subscription.expired`
  for a user with a saved country who no longer has active Ultra → `remove` (`SubscriptionExpiredConsumer._flag_dedicated_ip`).
  If the DM fails (support blocked the bot), the same step goes to notify.bdtfs.com General as before (`APP_NOTIFY_URL`,
  `APP_NOTIFY_TOKEN`).
- **Profile.** «🌐 Выделенный IP» on the Subscription screen (Ultra users only) sends the saved country and its server
  name, or the country prompt when nothing is saved (also covers users granted Ultra by hand).
- Not covered: web buyers without Telegram get no country prompt; a plan change from Ultra to another plan sends no card
  until that subscription expires.
