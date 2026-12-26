"""Tells customers that a server is down and that it works again (COM-231).

Off unless APP_OUTAGE_NOTICES_ENABLED is on. Once a minute the bot reads the node monitor. A server
that has been down for ten minutes opens one incident, and the bot sends the owner the exact text
with "send" and "skip" buttons. Nothing reaches a customer without that tap. After the server has
been back for five minutes the same happens with the "works again" text, only if the first one was
sent and only for the people who got it. One incident at a time, at most one pair of messages.
"""

import asyncio
import json
import re
import time
from dataclasses import dataclass
from html import escape
from typing import Any, Literal, Optional

import httpx
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter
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

DOWN_SECONDS = 10 * 60
RECOVERED_SECONDS = 5 * 60
OFFER_TTL_SECONDS = 12 * 60 * 60
STATE_TTL_SECONDS = 7 * 24 * 60 * 60
LOCK_SECONDS = 10 * 60
SEND_PAUSE_SECONDS = 0.05
MAX_ALTERNATIVES = 2

Kind = Literal["down", "up"]
_METRIC = re.compile(r"^compono_node_up\{(?P<labels>.*)\}\s+(?P<value>\S+)$")
_NAME = re.compile(r'(?:^|,)name="(?P<name>(?:[^"\\]|\\.)*)"')
_EGRESS = re.compile(r"^compono_monitor_egress_up(?:\{.*\})?\s+(?P<value>\S+)$")


class OutageNoticesConfig(BaseConfig, env_prefix="APP_OUTAGE_NOTICES_"):
    enabled: bool = False
    metrics_url: str = (
        "http://compono-node-monitor.compono-node-monitor.svc.cluster.local:9090/metrics"
    )
    # Customers in Russia connect through these; the direct ones are blocked there anyway.
    server_filter: str = "Белый список"


@dataclass
class Incident:
    id: int
    servers: list[str]
    alternatives: list[str]
    started: float
    # offered: waits for a tap; sent or skipped: decided; up_offered: "works again" waits for a tap.
    stage: str = "offered"
    offered_at: float = 0
    up_since: Optional[float] = None


def parse_servers(text: str, server_filter: str) -> Optional[dict[str, bool]]:
    """Server name to "is up"; None when the monitor itself cannot be trusted."""
    servers: dict[str, bool] = {}
    for line in text.splitlines():
        if egress := _EGRESS.match(line):
            if float(egress["value"]) != 1:
                return None
        elif metric := _METRIC.match(line):
            name = _NAME.search(metric["labels"])
            if name and server_filter in name["name"]:
                servers[name["name"]] = float(metric["value"]) == 1
    return servers or None


async def read_servers(config: OutageNoticesConfig) -> Optional[dict[str, bool]]:
    try:
        async with httpx.AsyncClient(timeout=10, trust_env=False) as client:
            response = await client.get(config.metrics_url)
            response.raise_for_status()
        return parse_servers(response.text, config.server_filter)
    except (httpx.HTTPError, ValueError) as exception:
        logger.warning(f"Outage notices: the node monitor did not answer: {exception}")
        return None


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
        self.incident: Optional[Incident] = None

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
        self.incident = Incident(**state["incident"]) if state.get("incident") else None

    async def _save(self) -> None:
        state = {
            "down_since": self.down_since,
            "incident": vars(self.incident) if self.incident else None,
        }
        await self.redis.set(
            OutageStateKey().pack(), json.dumps(state, ensure_ascii=False), ex=STATE_TTL_SECONDS
        )

    async def _advance(self, servers: dict[str, bool], now: float) -> None:
        self.down_since = {
            name: self.down_since.get(name, now) for name, is_up in servers.items() if not is_up
        }
        incident = self.incident
        if incident is not None:
            await self._follow(incident, servers, now)
        waits_for_up_tap = self.incident is not None and self.incident.stage == "up_offered"
        if self.incident is None or waits_for_up_tap:
            await self._open(servers, now)

    async def _open(self, servers: dict[str, bool], now: float) -> None:
        long_down = sorted(n for n, since in self.down_since.items() if now - since >= DOWN_SECONDS)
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
        self.incident = incident
        if not incident.alternatives:
            # Nothing to switch to, so there is no approved text to send.
            incident.stage = "skipped"
            await self._tell_owner("ntf-outage-all-down", incident, now)
            return
        await self._offer("down", incident, now)

    async def _follow(self, incident: Incident, servers: dict[str, bool], now: float) -> None:
        if incident.stage == "up_offered":
            await self._finish(incident, now)
            return
        if incident.stage == "offered":
            decision = await self._decision(incident, "down")
            if decision == "send":
                await self._send_down(incident, servers, now)
            elif decision == "skip":
                incident.stage = "skipped"
        if self.incident is None or not self._recovered(incident, now):
            return
        if incident.stage == "sent":
            incident.stage = "up_offered"
            incident.offered_at = now
            await self._offer("up", incident, now)
        else:
            self.incident = None

    async def _finish(self, incident: Incident, now: float) -> None:
        decision = await self._decision(incident, "up")
        if decision == "send":
            if any(name in self.down_since for name in incident.servers):
                await self._tell_owner("ntf-outage-changed", incident, now)
            else:
                await self._send("up", incident)
        if decision or now - incident.offered_at > OFFER_TTL_SECONDS:
            self.incident = None

    def _recovered(self, incident: Incident, now: float) -> bool:
        if any(name in self.down_since for name in incident.servers):
            incident.up_since = None
            return False
        incident.up_since = incident.up_since or now
        return now - incident.up_since >= RECOVERED_SECONDS

    async def _send_down(self, incident: Incident, servers: dict[str, bool], now: float) -> None:
        still_down = all(name in self.down_since for name in incident.servers)
        if still_down and all(servers.get(name) for name in incident.alternatives):
            await self._send("down", incident)
            incident.stage = "sent"
        elif await self._delivered(incident, "down"):
            # A restart cut the sending short. Those who got the message must also get the next one.
            incident.stage = "sent"
        else:
            # The approved text is no longer true: a new one is offered if the server stays down.
            await self._tell_owner("ntf-outage-changed", incident, now)
            self.incident = None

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
        kwargs = {**_text_kwargs(incident), "minutes": int((now - incident.started) // 60)}
        await self.notifications.notify_super_dev(
            MessagePayload.not_deleted(
                i18n_key=i18n_key, i18n_kwargs=kwargs, reply_markup=reply_markup
            )
        )

    async def _send(self, kind: Kind, incident: Incident) -> None:
        """Skips whoever was already sent it, so a restart continues where it stopped."""
        done = await self._delivered(incident, kind)
        if kind == "down":
            recipients = await self.billing.active_customer_ids()
        else:
            recipients = [i for i, got in (await self._delivered(incident, "down")).items() if got]
        for telegram_id in recipients:
            if telegram_id in done:
                continue
            done[telegram_id] = await self._send_one(telegram_id, kind, incident)
            await self.redis.set(
                OutageDeliveredKey(incident_id=incident.id, kind=kind).pack(),
                json.dumps(done),
                ex=STATE_TTL_SECONDS,
            )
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

    async def _delivered(self, incident: Incident, kind: Kind) -> dict[int, bool]:
        raw = await self.redis.get(OutageDeliveredKey(incident_id=incident.id, kind=kind).pack())
        return {int(key): value for key, value in json.loads(raw).items()} if raw else {}

    async def _send_one(self, telegram_id: int, kind: Kind, incident: Incident) -> bool:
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
                await asyncio.sleep(exception.retry_after)
            except TelegramAPIError as exception:
                logger.warning(f"Outage notice did not reach '{telegram_id}': {exception}")
                return False
        return False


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
    incident = (await _read_state(redis_client)).get("incident")
    stage = {"down": "offered", "up": "up_offered"}.get(kind)
    if not incident or incident["id"] != incident_id or incident["stage"] != stage:
        return None
    key = OutageDecisionKey(incident_id=incident_id, kind=kind).pack()
    return bool(await redis_client.set(key, decision, nx=True, ex=STATE_TTL_SECONDS))
