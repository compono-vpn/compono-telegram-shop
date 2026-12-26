from __future__ import annotations

from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram import Bot
from aiogram_dialog import BgManagerFactory

from src.core.config import AppConfig
from src.core.enums import PurchaseType
from src.infrastructure.billing import BillingClient
from src.infrastructure.kafka.consumer import UserNotificationConsumer
from src.infrastructure.taskiq.tasks.redirects import redirect_to_successed_payment_task
from src.services.notification import NotificationService
from src.services.user import UserService
from tests.conftest import make_user


def _setup():
    order: list[str] = []
    bg = MagicMock()

    async def started(*args, **kwargs):
        order.append("payment_message")

    bg.start = AsyncMock(side_effect=started)
    factory = MagicMock()
    factory.bg.return_value = bg
    billing = AsyncMock()
    billing.get_referral_by_referred.return_value = None
    billing.claim_user_reminder.return_value = True
    ntf = AsyncMock()

    async def sent(*args, **kwargs):
        order.append("survey")
        return MagicMock()

    ntf.notify_user.side_effect = sent
    return order, factory, billing, ntf


async def _run(user, purchase_type, factory, billing, ntf):
    deps = {
        Bot: MagicMock(),
        BgManagerFactory: factory,
        BillingClient: billing,
        NotificationService: ntf,
        AppConfig: MagicMock(),
    }
    container = AsyncMock()
    container.get.side_effect = lambda dependency, **kwargs: deps[dependency]
    await redirect_to_successed_payment_task.original_func(
        user=user, purchase_type=purchase_type, dishka_container=container
    )


class TestPaymentSuccessAsksTheSource:
    async def test_survey_follows_the_success_message(self):
        order, factory, billing, ntf = _setup()
        await _run(make_user(), PurchaseType.NEW, factory, billing, ntf)

        assert order == ["payment_message", "survey"]
        billing.claim_user_reminder.assert_awaited_once_with(1750352084, "SOURCE_SURVEY", "v1")
        assert ntf.notify_user.await_args.kwargs["payload"].i18n_key == "ntf-source-survey-prompt"

    async def test_user_with_a_source_tag_is_not_asked(self):
        order, factory, billing, ntf = _setup()
        user = make_user()
        object.__setattr__(user, "source", "home-hero")
        await _run(user, PurchaseType.NEW, factory, billing, ntf)

        assert order == ["payment_message"]
        billing.claim_user_reminder.assert_not_called()

    async def test_referred_user_is_not_asked(self):
        order, factory, billing, ntf = _setup()
        billing.get_referral_by_referred.return_value = MagicMock(ReferrerTelegramID=7)
        await _run(make_user(), PurchaseType.NEW, factory, billing, ntf)

        assert order == ["payment_message"]
        billing.claim_user_reminder.assert_not_called()

    async def test_failing_survey_never_breaks_the_success_message(self):
        order, factory, billing, ntf = _setup()
        ntf.notify_user.side_effect = RuntimeError("telegram down")
        await _run(make_user(), PurchaseType.RENEW, factory, billing, ntf)

        assert order == ["payment_message"]


def _consumer(user, factory, billing, ntf) -> UserNotificationConsumer:
    deps = {
        Bot: MagicMock(),
        BgManagerFactory: factory,
        BillingClient: billing,
        NotificationService: ntf,
        UserService: MagicMock(get=AsyncMock(return_value=user)),
        AppConfig: MagicMock(),
    }

    @asynccontextmanager
    async def container():
        yield MagicMock(get=AsyncMock(side_effect=lambda dependency: deps[dependency]))

    consumer = UserNotificationConsumer(MagicMock(), MagicMock())
    consumer._container = container
    return consumer


PAID = {"redirect_to": "subscription_success", "purchase_type": "NEW"}


class TestBillingRedirectAsksTheSource:
    @pytest.fixture(autouse=True)
    def _country(self, monkeypatch):
        self.country = AsyncMock(return_value=False)
        monkeypatch.setattr("src.infrastructure.kafka.consumer.offer_country_choice", self.country)

    async def test_survey_follows_the_success_message(self):
        order, factory, billing, ntf = _setup()
        self.country.side_effect = lambda **kwargs: order.append("country")

        await _consumer(make_user(), factory, billing, ntf)._handle_redirect(1750352084, PAID)

        assert order == ["payment_message", "country", "survey"]
        billing.claim_user_reminder.assert_awaited_once_with(1750352084, "SOURCE_SURVEY", "v1")

    async def test_redelivered_event_does_not_ask_twice(self):
        order, factory, billing, ntf = _setup()
        billing.claim_user_reminder.side_effect = [True, False]
        consumer = _consumer(make_user(), factory, billing, ntf)

        await consumer._handle_redirect(1750352084, PAID)
        await consumer._handle_redirect(1750352084, PAID)

        assert order.count("survey") == 1

    async def test_failed_country_offer_does_not_stop_the_survey(self):
        order, factory, billing, ntf = _setup()
        billing.get_current_subscription.side_effect = RuntimeError("billing down")

        await _consumer(make_user(), factory, billing, ntf)._handle_redirect(1750352084, PAID)

        assert order == ["payment_message", "survey"]

    async def test_failing_survey_never_breaks_the_success_message(self):
        order, factory, billing, ntf = _setup()
        ntf.notify_user.side_effect = RuntimeError("telegram down")

        await _consumer(make_user(), factory, billing, ntf)._handle_redirect(1750352084, PAID)

        assert order == ["payment_message"]
        self.country.assert_awaited_once()

    async def test_unknown_user_is_not_asked(self):
        order, factory, billing, ntf = _setup()

        await _consumer(None, factory, billing, ntf)._handle_redirect(1750352084, PAID)

        assert order == ["payment_message"]
        billing.claim_user_reminder.assert_not_called()

    async def test_proxy_payment_is_not_asked(self):
        order, factory, billing, ntf = _setup()

        await _consumer(make_user(), factory, billing, ntf)._handle_redirect(
            1750352084, {"redirect_to": "proxy_success"}
        )

        assert order == ["payment_message"]
        billing.claim_user_reminder.assert_not_called()
