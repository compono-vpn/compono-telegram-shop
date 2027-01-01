from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any, Iterator
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from dishka import Provider, Scope, make_async_container
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.testclient import TestClient
from remnapy.models.hwid import HwidDeviceDto

from src.api.mini_app.auth import current_user
from src.api.mini_app.checkout import can_buy, purchase_type_for
from src.api.mini_app.routes import PREFIX, _connect_label, _connect_url, register_mini_app, router
from src.core.enums import MiniAppAudience, PurchaseType, SubscriptionStatus
from src.infrastructure.billing import BillingClient
from src.infrastructure.billing.client import BillingClientError
from src.services.experiment import ExperimentService
from src.services.mini_app_button import set_mini_app_button
from src.services.remnawave import RemnawaveService
from src.services.trial_activation import Connection
from tests.conftest import make_subscription, make_user


def device(hwid: str, model: str | None) -> HwidDeviceDto:
    now = datetime.now(timezone.utc)
    return HwidDeviceDto(
        hwid=hwid, userUuid=uuid4(), platform="iOS", deviceModel=model, createdAt=now, updatedAt=now
    )


@pytest.fixture
def services() -> dict[type, Any]:
    billing = MagicMock(spec=BillingClient)
    billing.get_trial_plan = AsyncMock(return_value=SimpleNamespace(ID=4))
    billing.create_trial_subscription = AsyncMock()
    experiments = MagicMock(spec=ExperimentService)
    experiments.is_trial_offer_enabled = AsyncMock(return_value=True)
    remnawave = MagicMock(spec=RemnawaveService)
    remnawave.get_devices_user = AsyncMock(
        return_value=[device("own/1", "iPhone 15"), device("own2", None)]
    )
    remnawave.delete_device = AsyncMock(return_value=1)
    return {BillingClient: billing, ExperimentService: experiments, RemnawaveService: remnawave}


@pytest.fixture
def visitor() -> Any:
    return make_user()


@pytest.fixture
def client(services: dict[type, Any], visitor: Any) -> Iterator[TestClient]:
    provider = Provider(scope=Scope.APP)
    for kind in services:
        provider.from_context(provides=kind)
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[current_user] = lambda: visitor
    # The other routes need services these tests do not touch.
    setup_dishka(make_async_container(provider, context=services, skip_validation=True), app)
    with TestClient(app) as test_client:
        yield test_client


def test_purchase_type_follows_the_current_subscription() -> None:
    assert purchase_type_for(make_user(), 1) == PurchaseType.NEW
    trial = make_subscription(plan_id=1)
    trial.is_trial = True
    assert purchase_type_for(make_user(subscription=trial), 1) == PurchaseType.NEW
    paid = make_user(subscription=make_subscription(plan_id=1))
    assert purchase_type_for(paid, 1) == PurchaseType.RENEW
    assert purchase_type_for(paid, 2) == PurchaseType.CHANGE


def test_a_disabled_subscription_cannot_be_paid_over() -> None:
    subscription = make_subscription()
    assert can_buy(make_user(subscription=subscription))
    subscription.status = SubscriptionStatus.DISABLED
    assert not can_buy(make_user(subscription=subscription))


def test_an_unlimited_subscription_is_not_sold_again() -> None:
    subscription = make_subscription()
    subscription.expire_at = datetime(2099, 1, 1, tzinfo=timezone.utc)
    assert not can_buy(make_user(subscription=subscription))


def test_devices_are_listed_and_only_own_ones_removed(
    client: TestClient, visitor: Any, services: dict[type, Any]
) -> None:
    visitor.current_subscription = make_subscription(device_limit=2)
    remnawave = services[RemnawaveService]

    assert client.get(f"{PREFIX}/devices").json() == {
        "limit": 2,
        "devices": [
            {"id": "own/1", "title": "iPhone 15", "sub": "iOS"},
            {"id": "own2", "title": "iOS", "sub": None},
        ],
    }
    assert client.delete(f"{PREFIX}/devices/somebody").status_code == 404
    remnawave.delete_device.assert_not_awaited()
    assert client.delete(f"{PREFIX}/devices/own%2F1").status_code == 200
    remnawave.delete_device.assert_awaited_once_with(user=visitor, hwid="own/1")


def test_trial_starts_once(client: TestClient, visitor: Any, services: dict[type, Any]) -> None:
    billing = services[BillingClient]

    assert client.post(f"{PREFIX}/trial").status_code == 200
    billing.create_trial_subscription.assert_awaited_once_with(visitor.telegram_id, 4)

    billing.create_trial_subscription.side_effect = BillingClientError(409, "already used trial")
    assert client.post(f"{PREFIX}/trial").json() == {"detail": "trial_used"}


def test_no_trial_for_a_customer_or_outside_the_experiment(
    client: TestClient, visitor: Any, services: dict[type, Any]
) -> None:
    services[ExperimentService].is_trial_offer_enabled.return_value = False
    assert client.post(f"{PREFIX}/trial").json() == {"detail": "trial_unavailable"}
    services[ExperimentService].is_trial_offer_enabled.return_value = True
    visitor.current_subscription = make_subscription()
    assert client.post(f"{PREFIX}/trial").status_code == 409
    services[BillingClient].create_trial_subscription.assert_not_awaited()


@pytest.mark.parametrize(
    "audience, chat_id, host, shown",
    [
        (MiniAppAudience.ADMINS, 7, "", "bot.example.com"),
        (MiniAppAudience.EVERYONE, None, "mirror.example.org", "mirror.example.org"),
    ],
)
async def test_menu_button_reaches_only_the_chosen_chats(
    audience: MiniAppAudience, chat_id: int | None, host: str, shown: str
) -> None:
    bot = AsyncMock()
    config = MagicMock(mini_app_for=audience, mini_app_host=host)
    config.bot.dev_id = 7
    config.domain.get_secret_value.return_value = "bot.example.com"

    await set_mini_app_button(bot, config)

    sent = bot.set_chat_menu_button.await_args.kwargs
    assert sent["chat_id"] == chat_id
    assert sent["menu_button"].web_app.url == f"https://{shown}/api/v1/app/"


async def test_menu_button_is_left_alone_when_the_app_is_off() -> None:
    bot = AsyncMock()
    await set_mini_app_button(bot, MagicMock(mini_app_for=MiniAppAudience.NOBODY))
    bot.set_chat_menu_button.assert_not_awaited()


def test_the_app_is_sent_compressed(tmp_path) -> None:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html></html>")
    (tmp_path / "assets" / "index.js").write_text("let a = 1;" * 1000)
    app = FastAPI()
    register_mini_app(app, tmp_path)

    response = TestClient(app).get(f"{PREFIX}/assets/index.js")

    assert response.headers["content-encoding"] == "gzip"
    assert response.text == "let a = 1;" * 1000


@pytest.mark.parametrize(
    ("used", "has_room", "more", "label", "page"),
    [
        (False, True, False, "Подключить VPN", "connect"),
        (True, True, True, "Подключить ещё устройство", "connect"),
        (True, False, False, "Инструкция", "guide"),
    ],
)
def test_only_a_connected_customer_with_room_gets_the_code(
    used, has_room, more, label, page
) -> None:
    connection = Connection(used=used, has_room=has_room)

    assert connection.takes_another_device is more
    assert _connect_label(connection) == label
    url = _connect_url(connection, "https://sub.test/connect/FakeSubToken0001", "https://site.test")
    assert url == f"https://site.test/{page}/FakeSubToken0001"
