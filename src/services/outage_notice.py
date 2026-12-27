"""Tells customers that a server is down and that it works again (COM-231).

Off unless APP_OUTAGE_NOTICES_ENABLED is on. Once a minute the bot reads the node monitor. A server
that has been down for ten minutes opens one incident, and the bot sends the owner the exact text
with "send" and "skip" buttons. Nothing reaches a customer without that tap. After the server has
been back for five minutes the same happens with the "works again" text, only if the first one was
sent and only for the people who got it. Each outage gives a customer at most one pair of messages.
"""

import asyncio
import json
import re
import time
from dataclasses import dataclass
from html import escape
from typing import Any, Literal, Optional

import httpx
from aiogram.exceptions import TelegramAPIError, TelegramNetworkError, TelegramRetryAfter
from loguru import logger
from redis.asyncio import Redis

from src.bot.keyboards import get_outage_notice_keyboard
from src.core.config.base import BaseConfig
from src.core.enums import Locale
from src.core.storage.keys import (
    OutageDecisionKey,
    OutageDeliveredKey,
    OutageLockKey,
    OutageStateKey,
)
from src.core.utils.message_payload import MessagePayload
from src.infrastructure.billing import BillingClient
from src.models.dto import BaseUserDto
from src.services.notification import NotificationService
from src.services.telegram_connect_retry import is_connect_failure

DOWN_SECONDS = 10 * 60
RECOVERED_SECONDS = 5 * 60
# Without a reading for this long nobody knows what happened meanwhile, so all clocks start anew.
GAP_SECONDS = 3 * 60
OFFER_TTL_SECONDS = 12 * 60 * 60
DECISION_TTL_SECONDS = 60 * 60
STATE_TTL_SECONDS = 7 * 24 * 60 * 60
LOCK_SECONDS = 10 * 60
SEND_PAUSE_SECONDS = 0.05
MAX_ALTERNATIVES = 2

Kind = Literal["down", "up"]
_METRIC = re.compile(r"^compono_node_up\{(?P<labels>.*)\}\s+(?P<value>\S+)$")
_NAME = re.compile(r'(?:^|,)name="(?P<name>(?:[^"\\]|\\.)*)"')
_EGRESS = re.compile(r"^compono_monitor_egress_up(?:\{.*\})?\s+(?P<value>\S+)$")
_FETCH = re.compile(
    r'^compono_subscription_fetch_up\{(?:.*,)?host="(?P<host>[^"]*)".*\}\s+(?P<value>\S+)$'
)
# The monitor's own alerts skip these placeholder entries of the subscription too.
_PLACEHOLDER = 'address="0.0.0.0"'


class OutageNoticesConfig(BaseConfig, env_prefix="APP_OUTAGE_NOTICES_"):
    enabled: bool = False
    metrics_url: str = (
        "http://compono-node-monitor.compono-node-monitor.svc.cluster.local:9090/metrics"
    )
    # Customers in Russia connect through these; the direct ones are blocked there anyway.
    server_filter: str = "Белый список"
    # The host the monitor reads the server list from. While that fails, its readings are old.
    # The monitor also reports mirrors of the list, which say nothing about the readings.
    subscription_host: str = "getfastlink.online"


@dataclass
class Incident:
    id: int
    servers: list[str]
    alternatives: list[str]
    started: float
    # offered: waits for a tap; sent or skipped: decided; up_offered: "works again" waits for a tap;
    # all_down: there was nothing to switch to; closed: over, forgotten at the end of the tick.
    stage: str = "offered"
    offered_at: float = 0
    up_since: Optional[float] = None


def parse_servers(
    text: str, server_filter: str, subscription_host: str
) -> Optional[dict[str, bool]]:
    """Server name to "is up"; None when the monitor itself cannot be trusted."""
    servers: dict[str, bool] = {}
    for line in text.splitlines():
        if egress := _EGRESS.match(line):
            if float(egress["value"]) != 1:
                return None
        elif fetch := _FETCH.match(line):
            if fetch["host"] == subscription_host and float(fetch["value"]) != 1:
                return None
        elif metric := _METRIC.match(line):
            name = _NAME.search(metric["labels"])
            if name and server_filter in name["name"] and _PLACEHOLDER not in metric["labels"]:
                is_up = float(metric["value"]) == 1
                servers[name["name"]] = is_up and servers.get(name["name"], True)
    return servers or None


async def read_page(config: OutageNoticesConfig) -> tuple[str, Optional[dict[str, bool]]]:
    """The node monitor's page and the servers on it, None when it cannot be trusted."""
    try:
        async with httpx.AsyncClient(timeout=10, trust_env=False) as client:
            response = await client.get(config.metrics_url)
            response.raise_for_status()
        servers = parse_servers(response.text, config.server_filter, config.subscription_host)
        if servers is None:
            logger.warning("Outage notices: the node monitor cannot see the servers right now")
        return response.text, servers
    except (httpx.HTTPError, ValueError) as exception:
        logger.warning(f"Outage notices: the node monitor did not answer: {exception}")
        return "", None


async def read_servers(config: OutageNoticesConfig) -> Optional[dict[str, bool]]:
    return (await read_page(config))[1]


class OutageNotices:
    def __init__(
        self,
        redis_client: Redis,
        billing: BillingClient,
        notification_service: NotificationService,
    ) -> None:
        self.redis = redis_client
        self.billing = billing
        self.notifications = notification_service
        self.down_since: dict[str, float] = {}
        self.incidents: list[Incident] = []
        self.checked_at: float = 0

    async def tick(self, servers: Optional[dict[str, bool]], now: Optional[float] = None) -> None:
        if servers is None:
            return
        if not await self.redis.set(OutageLockKey().pack(), "1", nx=True, ex=LOCK_SECONDS):
            return
        try:
            await self._load()
            await self._advance(servers, time.time() if now is None else now)
            await self._save()
        finally:
            await self.redis.delete(OutageLockKey().pack())

    async def _load(self) -> None:
        state = await _read_state(self.redis)
        self.down_since = state.get("down_since", {})
        self.checked_at = state.get("checked_at", 0)
        self.incidents = [Incident(**incident) for incident in state.get("incidents", [])]

    async def _save(self) -> None:
        state = {
            "down_since": self.down_since,
            "checked_at": self.checked_at,
            "incidents": [vars(incident) for incident in self.incidents],
        }
        await self.redis.set(
            OutageStateKey().pack(), json.dumps(state, ensure_ascii=False), ex=STATE_TTL_SECONDS
        )

    async def _advance(self, servers: dict[str, bool], now: float) -> None:
        if now - self.checked_at > GAP_SECONDS:
            self.down_since = {}
            for incident in self.incidents:
                incident.up_since = None
        self.checked_at = now
        self.down_since = {
            name: self.down_since.get(name, now) for name, is_up in servers.items() if not is_up
        }
        for incident in self.incidents:
            await self._follow(incident, servers, now)
            if now - incident.started > STATE_TTL_SECONDS:
                incident.stage = "closed"
        self.incidents = [i for i in self.incidents if i.stage != "closed"]
        await self._open(servers, now)

    async def _open(self, servers: dict[str, bool], now: float) -> None:
        known = {name for incident in self.incidents for name in incident.servers}
        long_down = sorted(
            name for name in self.down_since if name not in known and self._long_down(name, now)
        )
        if not long_down:
            return
        incident = Incident(
            id=int(now),
            servers=long_down,
            alternatives=sorted(name for name, is_up in servers.items() if is_up)[
                :MAX_ALTERNATIVES
            ],
            started=min(self.down_since[name] for name in long_down),
            offered_at=now,
        )
        if incident.alternatives:
            await self._offer("down", incident, now)
        else:
            incident.stage = "all_down"
            await self._tell_owner("ntf-outage-all-down", incident, now)
        self.incidents.append(incident)

    def _long_down(self, name: str, now: float) -> bool:
        return name in self.down_since and now - self.down_since[name] >= DOWN_SECONDS

    async def _follow(self, incident: Incident, servers: dict[str, bool], now: float) -> None:
        if incident.stage == "up_offered":
            await self._finish(incident, servers, now)
            return
        if incident.stage == "all_down" and any(servers.values()):
            # Now there is something to switch to, so servers still down get a proper offer.
            incident.stage = "closed"
            return
        if incident.stage == "offered":
            decision = await self._decision(incident, "down")
            if decision == "send":
                await self._send_down(incident, servers, now)
            elif decision == "skip":
                incident.stage = "skipped"
        if incident.stage == "closed" or not self._recovered(incident, servers, now):
            return
        if incident.stage == "sent":
            await self._offer("up", incident, now)
            incident.stage = "up_offered"
            incident.offered_at = now
        else:
            incident.stage = "closed"

    async def _finish(self, incident: Incident, servers: dict[str, bool], now: float) -> None:
        decision = await self._decision(incident, "up")
        if not decision and any(self._long_down(name, now) for name in incident.servers):
            # A new outage of the same server gets its own pair of messages.
            incident.stage = "closed"
            return
        if decision == "send" and not _all_up(incident.servers, servers):
            # Customers were promised this message, so it is offered again after the next recovery.
            await self._tell_owner("ntf-outage-changed", incident, now)
            await self.redis.delete(OutageDecisionKey(incident_id=incident.id, kind="up").pack())
            incident.stage = "sent"
            incident.up_since = None
            return
        if decision == "send" and not await self._send("up", incident):
            return
        if decision or now - incident.offered_at > OFFER_TTL_SECONDS:
            incident.stage = "closed"

    def _recovered(self, incident: Incident, servers: dict[str, bool], now: float) -> bool:
        if not _all_up(incident.servers, servers):
            incident.up_since = None
            return False
        incident.up_since = incident.up_since or now
        return now - incident.up_since >= RECOVERED_SECONDS

    async def _send_down(self, incident: Incident, servers: dict[str, bool], now: float) -> None:
        still_down = all(servers.get(name) is False for name in incident.servers)
        if still_down and _all_up(incident.alternatives, servers):
            if await self._send("down", incident):
                incident.stage = "sent"
        elif await self._delivered(incident, "down"):
            # A restart cut the sending short. Those who got the message must also get the next one.
            incident.stage = "sent"
        else:
            # The approved text is no longer true: a new one is offered if the server stays down.
            await self._tell_owner("ntf-outage-changed", incident, now)
            incident.stage = "closed"

    async def _decision(self, incident: Incident, kind: Kind) -> Optional[str]:
        raw = await self.redis.get(OutageDecisionKey(incident_id=incident.id, kind=kind).pack())
        return raw.decode() if isinstance(raw, bytes) else raw

    async def _offer(self, kind: Kind, incident: Incident, now: float) -> None:
        await self._tell_owner(
            f"ntf-outage-offer-{kind}",
            incident,
            now,
            reply_markup=get_outage_notice_keyboard(kind, incident.id),
        )
        logger.info(f"Outage notice '{kind}' offered for {incident.servers}")

    async def _tell_owner(
        self, i18n_key: str, incident: Incident, now: float, reply_markup: Any = None
    ) -> None:
        kwargs = {**_text_kwargs(incident), "minutes": str(int((now - incident.started) // 60))}
        await self.notifications.notify_super_dev(
            MessagePayload.not_deleted(
                i18n_key=i18n_key, i18n_kwargs=kwargs, reply_markup=reply_markup
            )
        )

    async def _send(self, kind: Kind, incident: Incident) -> bool:
        """Skips whoever was already sent it, so a restart continues where it stopped.

        False when Telegram could not be reached: the next minute goes on with the rest.
        """
        done = await self._delivered(incident, kind)
        if kind == "down":
            recipients = await self.billing.active_customer_ids()
        else:
            recipients = [i for i, got in (await self._delivered(incident, "down")).items() if got]
        for telegram_id in recipients:
            if telegram_id in done:
                continue
            # Noted before sending: after a crash one person may miss it, nobody gets it twice.
            await self._note(incident, kind, done, telegram_id, False)
            reached = await self._send_one(telegram_id, kind, incident)
            await self._note(incident, kind, done, telegram_id, reached)
            if reached is None:
                return False
            await asyncio.sleep(SEND_PAUSE_SECONDS)
        delivered = sum(done.values())
        logger.info(f"Outage notice '{kind}' reached {delivered} of {len(done)} customers")
        try:
            await self.notifications.notify_super_dev(
                MessagePayload.not_deleted(
                    i18n_key="ntf-outage-report",
                    i18n_kwargs={"delivered": str(delivered), "total": str(len(done))},
                )
            )
        except TelegramAPIError:
            logger.opt(exception=True).warning("Could not report the outage notice to the owner")
        return True

    async def _note(
        self,
        incident: Incident,
        kind: Kind,
        done: dict[int, bool],
        telegram_id: int,
        reached: Optional[bool],
    ) -> None:
        if reached is None:
            del done[telegram_id]
        else:
            done[telegram_id] = reached
        await self.redis.set(
            OutageDeliveredKey(incident_id=incident.id, kind=kind).pack(),
            json.dumps(done),
            ex=STATE_TTL_SECONDS,
        )
        await self._keep_lock()

    async def _keep_lock(self, extra_seconds: int = 0) -> None:
        await self.redis.set(OutageLockKey().pack(), "1", ex=LOCK_SECONDS + extra_seconds)

    async def _delivered(self, incident: Incident, kind: Kind) -> dict[int, bool]:
        raw = await self.redis.get(OutageDeliveredKey(incident_id=incident.id, kind=kind).pack())
        return {int(key): value for key, value in json.loads(raw).items()} if raw else {}

    async def _send_one(self, telegram_id: int, kind: Kind, incident: Incident) -> Optional[bool]:
        """None when nothing was sent because Telegram could not be reached at all."""
        payload = MessagePayload(
            i18n_key=f"ntf-outage-{kind}",
            i18n_kwargs=_text_kwargs(incident),
            auto_delete_after=None,
        )
        user = BaseUserDto(telegram_id=telegram_id, name=str(telegram_id), language=Locale.RU)
        for _ in range(3):
            try:
                return bool(await self.notifications.notify_user(user=user, payload=payload))
            except TelegramRetryAfter as exception:
                await self._keep_lock(int(exception.retry_after))
                await asyncio.sleep(exception.retry_after)
            except TelegramNetworkError as exception:
                if is_connect_failure(exception):
                    logger.warning(f"Outage notices wait, Telegram is unreachable: {exception}")
                    return None
                # It may have arrived. Counted as reached, so that "works again" is not missed.
                logger.warning(f"Outage notice to '{telegram_id}' has no answer: {exception}")
                return True
            except TelegramAPIError as exception:
                logger.warning(f"Outage notice did not reach '{telegram_id}': {exception}")
                return False
        return False


def _all_up(names: list[str], servers: dict[str, bool]) -> bool:
    """A server the monitor no longer lists is not known to work."""
    return all(servers.get(name) is True for name in names)


def _text_kwargs(incident: Incident) -> dict[str, Any]:
    return {
        "servers": escape(", ".join(incident.servers)),
        "alternatives": escape(", ".join(incident.alternatives)),
        "count": len(incident.servers),
    }


async def _read_state(redis_client: Redis) -> dict[str, Any]:
    raw = await redis_client.get(OutageStateKey().pack())
    return json.loads(raw) if raw else {}


async def record_decision(
    redis_client: Redis, incident_id: int, kind: str, decision: str
) -> Optional[bool]:
    """True when recorded, False when it was decided before, None when the offer is out of date."""
    if not OutageNoticesConfig().enabled:
        return None
    stage = {"down": "offered", "up": "up_offered"}.get(kind)
    incidents = (await _read_state(redis_client)).get("incidents", [])
    if not any(i["id"] == incident_id and i["stage"] == stage for i in incidents):
        return None
    key = OutageDecisionKey(incident_id=incident_id, kind=kind).pack()
    return bool(await redis_client.set(key, decision, nx=True, ex=DECISION_TTL_SECONDS))
