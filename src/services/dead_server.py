"""Takes a dead server out of the customers' list and puts it back (COM-231).

Off unless APP_DEAD_SERVERS_ENABLED is on; until APP_DEAD_SERVERS_ACT is on too, it only tells the
owner what it would have done. A server counts as dead when the route through it fails and the
panel has lost it as well, both for thirty minutes. Only one server is hidden at a time, and none
while a second one has trouble: a wide failure is never the servers' own. It comes back after ten
healthy minutes, unless it was hidden twice within a day; then a person brings it back.

Only the hosts switched off here are switched on again, so a host disabled by hand stays disabled.
"""

import json
import re
import time
from dataclasses import dataclass, field
from html import escape
from typing import Any, Optional
from uuid import UUID

from httpx import HTTPError
from loguru import logger
from redis.asyncio import Redis
from remnapy import RemnawaveSDK
from remnapy.exceptions import ApiError
from remnapy.models import UpdateHostRequestDto

from src.core.config.base import BaseConfig
from src.core.storage.keys import DeadServerLockKey, DeadServerStateKey
from src.core.utils.message_payload import MessagePayload
from src.services.notification import NotificationService
from src.services.outage_notice import GAP_SECONDS

DEAD_SECONDS = 30 * 60
HEALTHY_SECONDS = 10 * 60
DAY_SECONDS = 24 * 60 * 60
STATE_TTL_SECONDS = 90 * DAY_SECONDS
LOCK_SECONDS = 5 * 60
MIN_DIRECT_RATIO = 0.8

_SAMPLE = re.compile(
    r"^(?P<metric>compono_exit_node_connected|compono_relay_upstream_success_ratio)"
    r"\{(?P<labels>.*)\}\s+(?P<value>\S+)$"
)
_LABEL = re.compile(r'(\w+)="((?:[^"\\]|\\.)*)"')
_NODE = re.compile(r"^(?P<code>[A-Z]{2})-")
_DIRECT = re.compile(r"^(?P<code>[a-z]{2})-direct\.")


class DeadServersConfig(BaseConfig, env_prefix="APP_DEAD_SERVERS_"):
    enabled: bool = False
    act: bool = False


@dataclass
class Readings:
    """Per country code: does the route work, is the panel connected, does the server answer."""

    routes: dict[str, bool]
    connected: dict[str, bool]
    reachable: dict[str, bool]
    names: dict[str, str]


@dataclass
class Hidden:
    code: str
    name: str
    since: float
    real: bool
    by_hand: bool = False
    hosts: list[str] = field(default_factory=list)
    healthy_since: Optional[float] = None
    # hiding: hosts are being switched off; hidden: all are off; restoring: being switched on.
    stage: str = "hiding"
    reminded_at: float = 0


def country_code(name: str) -> Optional[str]:
    """ "🇳🇱 Netherlands · Direct" to "NL", as the panel's nodes are named."""
    letters = [ord(char) - 0x1F1E6 for char in name.strip()[:2]]
    if len(letters) < 2 or not all(0 <= letter < 26 for letter in letters):
        return None
    code = "".join(chr(ord("A") + letter) for letter in letters)
    return "UK" if code == "GB" else code


def read_metrics(text: str, routes: dict[str, bool]) -> Readings:
    """`routes` are the outage notices' readings of the same page: route name to "is up"."""
    readings = Readings({}, {}, {}, {})
    for name, is_up in routes.items():
        if code := country_code(name):
            readings.routes[code] = is_up and readings.routes.get(code, True)
            readings.names[code] = name.split("·")[0].strip()
    ratios: dict[str, float] = {}
    for line in text.splitlines():
        if not (sample := _SAMPLE.match(line)):
            continue
        labels = dict(_LABEL.findall(sample["labels"]))
        value = float(sample["value"])
        if sample["metric"] == "compono_exit_node_connected":
            if node := _NODE.match(labels.get("name", "")):
                code = node["code"]
                # A country can have two nodes on one server: dead means that both are gone.
                readings.connected[code] = value == 1 or readings.connected.get(code, False)
        elif direct := _DIRECT.match(labels.get("sni", "")):
            code = direct["code"].upper()
            ratios[code] = max(value, ratios.get(code, 0))
    readings.reachable = {code: ratio >= MIN_DIRECT_RATIO for code, ratio in ratios.items()}
    return readings


class DeadServers:
    def __init__(
        self,
        redis_client: Redis,
        remnawave: RemnawaveSDK,
        notification_service: NotificationService,
        act: bool,
    ) -> None:
        self.redis = redis_client
        self.remnawave = remnawave
        self.notifications = notification_service
        self.act = act
        self.dead_since: dict[str, float] = {}
        self.hidden: Optional[Hidden] = None
        self.history: list[tuple[str, float]] = []
        self.warned: list[str] = []
        self.checked_at: float = 0

    async def tick(self, readings: Optional[Readings], now: Optional[float] = None) -> None:
        if readings is None:
            return
        lock = DeadServerLockKey().pack()
        if not await self.redis.set(lock, "1", nx=True, ex=LOCK_SECONDS):
            return
        try:
            await self._load()
            await self._advance(readings, time.time() if now is None else now)
            await self._save()
        finally:
            await self.redis.delete(lock)

    async def _load(self) -> None:
        raw = await self.redis.get(DeadServerStateKey().pack())
        state = json.loads(raw) if raw else {}
        self.dead_since = state.get("dead_since", {})
        self.hidden = Hidden(**state["hidden"]) if state.get("hidden") else None
        self.history = [(code, at) for code, at in state.get("history", [])]
        self.warned = state.get("warned", [])
        self.checked_at = state.get("checked_at", 0)

    async def _save(self) -> None:
        state = {
            "dead_since": self.dead_since,
            "hidden": vars(self.hidden) if self.hidden else None,
            "history": self.history,
            "warned": self.warned,
            "checked_at": self.checked_at,
        }
        await self.redis.set(
            DeadServerStateKey().pack(), json.dumps(state, ensure_ascii=False), ex=STATE_TTL_SECONDS
        )

    async def _advance(self, readings: Readings, now: float) -> None:
        if now - self.checked_at > GAP_SECONDS:
            # Nobody looked meanwhile, so all clocks start anew.
            self.dead_since = {}
            if self.hidden:
                self.hidden.healthy_since = None
        self.checked_at = now
        self.history = [(code, at) for code, at in self.history if now - at < DAY_SECONDS]
        dead = {
            code
            for code, is_up in readings.routes.items()
            if not is_up and readings.connected.get(code) is False
        }
        self.dead_since = {code: self.dead_since.get(code, now) for code in sorted(dead)}
        self.warned = [code for code in self.warned if code in dead]

        if self.hidden:
            await self._follow(self.hidden, readings, now)
        for code, since in self.dead_since.items():
            if now - since < DEAD_SECONDS or (self.hidden and self.hidden.code == code):
                continue
            troubled = {other for other, is_up in readings.routes.items() if not is_up} - {code}
            if self.hidden or troubled:
                await self._warn(code, readings)
            else:
                await self._hide(code, readings, now)

    async def _warn(self, code: str, readings: Readings) -> None:
        if code in self.warned:
            return
        self.warned.append(code)
        await self._tell("second", readings.names[code])

    async def _hide(self, code: str, readings: Readings, now: float) -> None:
        hosts = await self._hosts_to_hide(code)
        if not hosts:
            return
        self.hidden = Hidden(
            code=code,
            name=readings.names[code],
            since=now,
            real=self.act,
            by_hand=any(earlier == code for earlier, _ in self.history),
            hosts=hosts,
            reminded_at=now,
        )
        self.history.append((code, now))
        # Written down before the first change, so that a crash cannot leave a host off for good.
        await self._save()
        await self._switch(self.hidden, disabled=True, done="hidden")

    async def _hosts_to_hide(self, code: str) -> list[str]:
        try:
            hosts = (await self.remnawave.hosts.get_all_hosts()).root
        except (ApiError, HTTPError) as exception:
            logger.warning(f"Dead servers: the panel did not list its hosts: {exception}")
            return []
        return [
            str(host.uuid)
            for host in hosts
            if country_code(host.remark) == code and not host.is_disabled and not host.is_hidden
        ]

    async def _follow(self, hidden: Hidden, readings: Readings, now: float) -> None:
        if hidden.stage == "hiding":
            await self._switch(hidden, disabled=True, done="hidden")
            return
        if hidden.stage == "restoring":
            await self._switch(hidden, disabled=False, done="back")
            return
        if hidden.by_hand:
            if await self._is_listed_again(hidden):
                self.hidden = None
            return
        # The route of a hidden server is not measured: the monitor reads the customers' list.
        healthy = readings.connected.get(hidden.code) and readings.reachable.get(hidden.code)
        if hidden.real is False and readings.routes.get(hidden.code) is False:
            healthy = False
        if healthy:
            hidden.healthy_since = hidden.healthy_since or now
            if now - hidden.healthy_since >= HEALTHY_SECONDS:
                hidden.stage = "restoring"
                await self._save()
                await self._switch(hidden, disabled=False, done="back")
                return
        else:
            hidden.healthy_since = None
        if now - hidden.reminded_at >= DAY_SECONDS:
            hidden.reminded_at = now
            await self._tell("still", hidden.name, hidden.real)

    async def _is_listed_again(self, hidden: Hidden) -> bool:
        if not hidden.real:
            return True
        try:
            hosts = (await self.remnawave.hosts.get_all_hosts()).root
        except (ApiError, HTTPError) as exception:
            logger.warning(f"Dead servers: the panel did not list its hosts: {exception}")
            return False
        return not any(str(host.uuid) in hidden.hosts and host.is_disabled for host in hosts)

    async def _switch(self, hidden: Hidden, disabled: bool, done: str) -> None:
        """Asks for the same state again after a failure; the next minute goes on with the rest."""
        if hidden.real:
            try:
                for uuid in hidden.hosts:
                    await self.remnawave.hosts.update_host(
                        UpdateHostRequestDto(uuid=UUID(uuid), is_disabled=disabled)
                    )
            except (ApiError, HTTPError) as exception:
                logger.error(f"Dead servers: '{hidden.name}' not switched yet: {exception}")
                return
        logger.warning(
            f"Dead servers: '{hidden.name}' is {done}, hosts {hidden.hosts}, real {hidden.real}"
        )
        if done == "hidden":
            hidden.stage = "hidden"
        else:
            self.hidden = None
        # Saved first: a message that fails must not repeat the switching.
        await self._save()
        kind = "hidden-by-hand" if done == "hidden" and hidden.by_hand else done
        await self._tell(kind, hidden.name, hidden.real)

    async def _tell(self, kind: str, name: str, real: Optional[bool] = None) -> None:
        kwargs: dict[str, Any] = {
            "server": escape(name),
            "real": int(self.act if real is None else real),
        }
        try:
            await self.notifications.notify_super_dev(
                MessagePayload.not_deleted(i18n_key=f"ntf-dead-server-{kind}", i18n_kwargs=kwargs)
            )
        except Exception as exception:
            logger.error(f"Dead servers: could not tell the owner about '{name}': {exception}")
