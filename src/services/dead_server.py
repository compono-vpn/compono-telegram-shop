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
from typing import Any, Iterator, Optional
from uuid import UUID

from httpx import HTTPError
from loguru import logger
from redis.asyncio import Redis
from remnapy import RemnawaveSDK
from remnapy.exceptions import ApiError, NotFoundError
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
STUCK_SECONDS = 5 * 60
# The panel's own answer for a deleted host; any other 404 may be a wrong route.
HOST_NOT_FOUND = "A046"

_SAMPLE = re.compile(
    r"^(?P<metric>compono_exit_node_connected|compono_relay_upstream_success_ratio"
    r"|compono_relay_up|compono_subscription_fetch_timestamp_seconds)"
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
    stage_since: float = 0
    announced: bool = False
    stuck: bool = False
    reminded_at: float = 0

    def enter(self, stage: str, now: float) -> None:
        self.stage, self.stage_since, self.healthy_since = stage, now, None


def country_code(name: str) -> Optional[str]:
    """ "🇳🇱 Netherlands · Direct" to "NL", as the panel's nodes are named."""
    letters = [ord(char) - 0x1F1E6 for char in name.strip()[:2]]
    if len(letters) < 2 or not all(0 <= letter < 26 for letter in letters):
        return None
    return _same_code("".join(chr(ord("A") + letter) for letter in letters))


def _same_code(code: str) -> str:
    return "UK" if code == "GB" else code


def _samples(text: str) -> Iterator[tuple[str, dict[str, str], float]]:
    for line in text.splitlines():
        if sample := _SAMPLE.match(line):
            yield sample["metric"], dict(_LABEL.findall(sample["labels"])), float(sample["value"])


def read_metrics(text: str, routes: dict[str, bool], now: float) -> Optional[Readings]:
    """Reads the page; `routes` are the outage notices' readings of it: route name to "is up".

    None when the monitor has stopped measuring: its page then keeps the last values.
    """
    samples = list(_samples(text))
    fetches = [value for metric, _, value in samples if metric.endswith("_timestamp_seconds")]
    if now - max(fetches, default=0) > GAP_SECONDS:
        logger.warning("Dead servers: the node monitor has stopped measuring")
        return None
    readings = Readings({}, _connected(samples), _reachable(samples), {})
    for name, is_up in routes.items():
        if code := country_code(name):
            readings.routes[code] = is_up and readings.routes.get(code, True)
            readings.names[code] = name.split("·")[0].strip()
    return readings


def _connected(samples: list[tuple[str, dict[str, str], float]]) -> dict[str, bool]:
    """A country can have two nodes on one server: it is lost only when both are."""
    connected: dict[str, bool] = {}
    for metric, labels, value in samples:
        node = _NODE.match(labels.get("name", ""))
        if metric == "compono_exit_node_connected" and node:
            code = _same_code(node["code"])
            connected[code] = value == 1 or connected.get(code, False)
    return connected


def _reachable(samples: list[tuple[str, dict[str, str], float]]) -> dict[str, bool]:
    """A relay that does not answer keeps its last ratios on the page, so it does not count."""
    relays = {
        labels.get("relay")
        for metric, labels, value in samples
        if metric == "compono_relay_up" and value == 1
    }
    reachable: dict[str, bool] = {}
    for metric, labels, value in samples:
        direct = _DIRECT.match(labels.get("sni", ""))
        if metric.endswith("_success_ratio") and direct and labels.get("relay") in relays:
            code = _same_code(direct["code"].upper())
            reachable[code] = value >= MIN_DIRECT_RATIO or reachable.get(code, False)
    return reachable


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
        self.history: list[tuple[str, float, bool]] = []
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
        self.history = [tuple(entry) for entry in state.get("history", [])]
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
        self.history = [entry for entry in self.history if now - entry[1] < DAY_SECONDS]
        dead = {
            code
            for code, is_up in readings.routes.items()
            if not is_up and _is_lost(code, readings)
        }
        self.dead_since = {code: self.dead_since.get(code, now) for code in sorted(dead)}
        self.warned = [code for code in self.warned if code in dead]

        if self.hidden and self.act and not self.hidden.real:
            # Found in trial mode, so nothing was switched off yet.
            self.hidden = None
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
            by_hand=any(c == code and real == self.act for c, _, real in self.history),
            hosts=hosts,
            stage_since=now,
            reminded_at=now,
        )
        # Written down before the first change, so that a crash cannot leave a host off for good.
        await self._save()
        await self._switch(self.hidden, now)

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
        is_lost = _is_lost(hidden.code, readings) and not readings.routes.get(hidden.code)
        if hidden.stage == "hiding" and not is_lost:
            hidden.enter("restoring", now)
        elif hidden.stage == "restoring" and is_lost:
            hidden.enter("hiding", now)
        if hidden.stage != "hidden":
            await self._switch(hidden, now)
            return
        if hidden.by_hand and await self._is_listed_again(hidden, is_lost):
            self.hidden = None
            return
        # The route of a hidden server is not measured: the monitor reads the customers' list.
        healthy = (
            readings.connected.get(hidden.code)
            and readings.reachable.get(hidden.code)
            and readings.routes.get(hidden.code) is not False
        )
        hidden.healthy_since = (hidden.healthy_since or now) if healthy else None
        if (
            not hidden.by_hand
            and hidden.healthy_since
            and now - hidden.healthy_since >= HEALTHY_SECONDS
        ):
            hidden.enter("restoring", now)
            await self._save()
            await self._switch(hidden, now)
        elif now - hidden.reminded_at >= DAY_SECONDS:
            hidden.reminded_at = now
            await self._tell("still", hidden.name, hidden.real)

    async def _is_listed_again(self, hidden: Hidden, is_lost: bool) -> bool:
        if not hidden.real:
            # It never left the list: forgotten while still dead, it would be "hidden" every minute.
            return not is_lost
        try:
            hosts = (await self.remnawave.hosts.get_all_hosts()).root
        except (ApiError, HTTPError) as exception:
            logger.warning(f"Dead servers: the panel did not list its hosts: {exception}")
            return False
        return not any(str(host.uuid) in hidden.hosts and host.is_disabled for host in hosts)

    async def _switch(self, hidden: Hidden, now: float) -> None:
        """Whatever fails is asked for again the next minute; the other hosts do not wait for it."""
        hide = hidden.stage == "hiding"
        failed = [uuid for uuid in hidden.hosts if not await self._switch_host(hidden, uuid, hide)]
        if failed:
            if not hidden.stuck and now - hidden.stage_since >= STUCK_SECONDS:
                hidden.stuck = True
                await self._tell("stuck", hidden.name, hidden.real)
            return
        logger.warning(
            f"Dead servers: '{hidden.name}' {'hidden' if hide else 'back'}, "
            f"hosts {hidden.hosts}, real {hidden.real}"
        )
        # Saved first: a message that fails must not repeat the switching.
        if hide:
            kind = "hidden-by-hand" if hidden.by_hand else "hidden"
            hidden.stuck = False
            hidden.enter("hidden", now)
            should_tell, hidden.announced = not hidden.announced, True
            if should_tell:
                # Counted only now: a server that never left the list completely was not hidden.
                self.history.append((hidden.code, hidden.since, hidden.real))
        else:
            kind, should_tell = "back", hidden.announced or hidden.stuck
            self.hidden = None
        await self._save()
        if should_tell:
            await self._tell(kind, hidden.name, hidden.real)

    async def _switch_host(self, hidden: Hidden, uuid: str, hide: bool) -> bool:
        if not hidden.real:
            return True
        try:
            await self.remnawave.hosts.update_host(
                UpdateHostRequestDto(uuid=UUID(uuid), is_disabled=hide)
            )
        except (ApiError, HTTPError) as exception:
            if isinstance(exception, NotFoundError) and exception.error.code == HOST_NOT_FOUND:
                logger.warning(f"Dead servers: host {uuid} of '{hidden.name}' no longer exists")
                return True
            logger.error(f"Dead servers: host {uuid} of '{hidden.name}' not switched: {exception}")
            return False
        return True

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


def _is_lost(code: str, readings: Readings) -> bool:
    """Only for servers whose direct address is measured: that is how they are found healthy."""
    return readings.connected.get(code) is False and code in readings.reachable
