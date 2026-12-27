"""Dead servers (COM-231): one at a time, only when two checks agree, and always reversible."""

from __future__ import annotations

from types import SimpleNamespace
from uuid import UUID

import pytest
from remnapy.exceptions import ApiError

from src.services.dead_server import DeadServers, Readings, country_code, read_metrics
from tests.reminder_fakes import KvRedis
from tests.test_ruble_payments import _hub

NAMES = {"NL": "🇳🇱 Netherlands", "FI": "🇫🇮 Finland", "UK": "🇬🇧 United Kingdom"}
HOSTS = [
    (UUID(int=1), "🇳🇱 Netherlands · Белый список", False),
    (UUID(int=2), "🇳🇱 Netherlands · Direct", False),
    (UUID(int=3), "🇳🇱 Netherlands · Old", True),
    (UUID(int=4), "🇫🇮 Finland · Белый список", False),
    (UUID(int=5), "🇬🇧 United Kingdom · Белый список", False),
]


class World:
    def __init__(self, act: bool = True) -> None:
        self.act = act
        self.now = 1_000_000.0
        self.redis = KvRedis()
        self.hosts = [
            SimpleNamespace(uuid=uuid, remark=remark, is_disabled=off, is_hidden=False)
            for uuid, remark, off in HOSTS
        ]
        self.changes: list[tuple[int, bool]] = []
        self.failing: set[int] = set()
        self.told: list[str] = []
        self.owner_unreachable = False

    async def get_all_hosts(self):
        return SimpleNamespace(root=self.hosts)

    async def update_host(self, body):
        if body.uuid.int in self.failing:
            raise ApiError(500, SimpleNamespace(code="A1", message="no"))
        assert body.model_dump(exclude_none=True).keys() == {"uuid", "is_disabled"}
        next(h for h in self.hosts if h.uuid == body.uuid).is_disabled = body.is_disabled
        self.changes.append((body.uuid.int, body.is_disabled))

    async def _tell(self, payload):
        if self.owner_unreachable:
            raise RuntimeError("no Telegram")
        assert _hub().get(payload.i18n_key, **payload.i18n_kwargs)
        self.told.append(payload.i18n_key.removeprefix("ntf-dead-server-"))
        return True

    def off(self) -> set[int]:
        return {h.uuid.int for h in self.hosts if h.is_disabled}

    async def minutes(self, count, down=(), lost=None, unreachable=None) -> None:
        """down: the route fails; lost: the panel has no connection; both by default."""
        lost = down if lost is None else lost
        unreachable = lost if unreachable is None else unreachable
        for _ in range(count):
            self.now += 60
            listed = [
                code
                for code in NAMES
                if any(country_code(h.remark) == code and not h.is_disabled for h in self.hosts)
            ]
            readings = Readings(
                routes={code: code not in down for code in listed},
                connected={code: code not in lost for code in NAMES},
                reachable={code: code not in unreachable for code in NAMES},
                names={code: NAMES[code] for code in listed},
            )
            await self.tick(readings)

    async def tick(self, readings) -> None:
        servers = DeadServers(
            self.redis,
            SimpleNamespace(hosts=self),
            SimpleNamespace(notify_super_dev=self._tell),
            self.act,
        )
        await servers.tick(readings, self.now)


@pytest.mark.asyncio
async def test_a_dead_server_is_hidden_after_30_minutes_and_comes_back_after_10():
    world = World()
    await world.minutes(30, down=("NL",))
    assert world.changes == []
    await world.minutes(1, down=("NL",))
    assert world.changes == [(1, True), (2, True)]
    await world.minutes(60, lost=("NL",))
    assert world.told == ["hidden"]
    await world.minutes(10)
    assert world.off() == {1, 2, 3}
    await world.minutes(1)
    assert world.off() == {3}, "a host switched off by hand stays off"
    assert world.told == ["hidden", "back"]


@pytest.mark.asyncio
async def test_trial_mode_changes_nothing():
    world = World(act=False)
    await world.minutes(40, down=("NL",))
    await world.minutes(20)
    assert world.changes == []
    assert world.told == ["hidden", "back"]


@pytest.mark.asyncio
@pytest.mark.parametrize("lost", [(), ("FI",)])
async def test_one_check_alone_hides_nothing(lost):
    world = World()
    await world.minutes(90, down=("NL",), lost=lost)
    assert world.changes == [] and world.told == []


@pytest.mark.asyncio
async def test_a_wide_failure_hides_nothing_and_tells_once_per_server():
    world = World()
    await world.minutes(90, down=("NL", "FI", "UK"))
    assert world.changes == []
    assert world.told == ["second"] * 3


@pytest.mark.asyncio
async def test_nothing_is_hidden_while_another_route_fails():
    world = World()
    await world.minutes(90, down=("NL", "FI"), lost=("NL",))
    assert world.changes == [] and world.told == ["second"]


@pytest.mark.asyncio
async def test_a_second_dead_server_stays_listed():
    world = World()
    await world.minutes(31, down=("NL",))
    await world.minutes(40, down=("FI",), lost=("NL", "FI"))
    assert world.off() == {1, 2, 3}
    assert world.told == ["hidden", "second"]


@pytest.mark.asyncio
async def test_the_second_time_in_a_day_a_person_brings_it_back():
    world = World()
    for _ in range(2):
        await world.minutes(31, down=("NL",))
        await world.minutes(30)
    assert world.told == ["hidden", "back", "hidden-by-hand"]
    assert world.off() == {1, 2, 3}
    for host in world.hosts[:2]:
        host.is_disabled = False
    await world.minutes(1)
    await world.minutes(31, down=("FI",))
    assert world.told[-1] == "hidden", "the watch goes on once the hosts are listed again"


@pytest.mark.asyncio
async def test_short_recoveries_start_the_10_minutes_again():
    world = World()
    await world.minutes(31, down=("NL",))
    for _ in range(5):
        await world.minutes(9)
        await world.minutes(1, lost=("NL",))
    await world.minutes(15, lost=(), unreachable=("NL",))
    assert world.off() == {1, 2, 3}


@pytest.mark.asyncio
async def test_a_failed_change_goes_on_the_next_minute():
    world = World()
    world.failing = {2}
    await world.minutes(33, down=("NL",))
    assert world.off() == {1, 3} and world.told == []
    world.failing = set()
    await world.minutes(1, lost=("NL",))
    assert world.off() == {1, 2, 3} and world.told == ["hidden"]
    world.failing = {1}
    await world.minutes(12)
    assert 1 in world.off()
    world.failing = set()
    await world.minutes(1)
    assert world.off() == {3}


@pytest.mark.asyncio
async def test_a_message_that_fails_does_not_stop_or_repeat_the_change():
    world = World()
    world.owner_unreachable = True
    await world.minutes(40, down=("NL",))
    assert world.changes == [(1, True), (2, True)]


@pytest.mark.asyncio
async def test_clocks_start_anew_after_a_blind_spell():
    world = World()
    await world.minutes(29, down=("NL",))
    world.now += 20 * 60
    await world.minutes(29, down=("NL",))
    assert world.changes == []
    await world.tick(None)
    assert world.changes == []


@pytest.mark.asyncio
async def test_a_server_hidden_for_a_day_is_named_again():
    world = World()
    await world.minutes(31, down=("NL",))
    await world.minutes(24 * 60 + 1, lost=("NL",))
    assert world.told == ["hidden", "still"]


def test_readings_from_the_monitor_page():
    page = "\n".join(
        [
            'compono_exit_node_connected{address="a",name="LT-Vilnius-Exit-01"} 0',
            'compono_exit_node_connected{address="b",name="LT-Web-Direct"} 1',
            'compono_exit_node_connected{address="c",name="UK-Portsmouth-Exit-01"} 0',
            'compono_relay_upstream_success_ratio{address="c",relay="core-1",sni="uk-direct.cdn.x",tags="t"} 0.2',
            'compono_relay_upstream_success_ratio{address="c",relay="core-2",sni="uk-direct.cdn.x",tags="t"} 1',
            'compono_relay_upstream_success_ratio{address="d",relay="core-2",sni="other",tags="t"} 0',
        ]
    )
    readings = read_metrics(page, {"🇬🇧 United Kingdom · Белый список": False})
    assert readings.routes == {"UK": False}
    assert readings.names == {"UK": "🇬🇧 United Kingdom"}
    assert readings.connected == {"LT": True, "UK": False}
    assert readings.reachable == {"UK": True}
    assert country_code("→ Check Hosts tab") is None
