"""Dead servers (COM-231): one at a time, only when two checks agree, and always reversible."""

from __future__ import annotations

from types import SimpleNamespace
from uuid import UUID

import pytest
from remnapy.exceptions import ApiError, NotFoundError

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
        self.deleted: set[int] = set()
        self.not_found = "A046"
        self.told: list[str] = []
        self.owner_unreachable = False

    async def get_all_hosts(self):
        return SimpleNamespace(root=self.hosts)

    async def update_host(self, body):
        if body.uuid.int in self.deleted:
            raise NotFoundError(404, SimpleNamespace(code=self.not_found, message="gone"))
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
async def test_trial_mode_tells_of_a_second_time_in_a_day_only_once():
    world = World(act=False)
    await world.minutes(40, down=("NL",))
    await world.minutes(20)
    await world.minutes(40, down=("NL",))
    assert world.told == ["hidden", "back", "hidden-by-hand"]
    await world.minutes(1)
    await world.minutes(31, down=("FI",))
    assert world.told[-1] == "hidden", "the watch goes on once the server works again"


@pytest.mark.asyncio
async def test_a_server_found_dead_in_trial_mode_is_hidden_once_the_trial_ends():
    world = World(act=False)
    await world.minutes(40, down=("NL",))
    world.act = True
    await world.minutes(1, down=("NL",))
    assert world.off() == {1, 2, 3} and world.told == ["hidden", "hidden"]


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
    await world.minutes(1, down=("NL",))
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


@pytest.mark.asyncio
async def test_a_host_that_fails_or_is_gone_does_not_keep_the_others_off():
    world = World()
    await world.minutes(31, down=("NL",))
    world.failing = {1}
    await world.minutes(30)
    assert world.off() == {1, 3}
    assert world.told == ["hidden", "stuck"]
    world.failing, world.deleted, world.not_found = set(), {1}, "other"
    await world.minutes(1)
    assert world.told == ["hidden", "stuck"], "a wrong route is not a deleted host"
    world.not_found = "A046"
    await world.minutes(1)
    assert world.told == ["hidden", "stuck", "back"]


@pytest.mark.asyncio
async def test_a_server_that_recovers_before_it_is_fully_hidden_is_listed_again():
    world = World()
    world.failing = {2}
    await world.minutes(33, down=("NL",))
    assert 1 in world.off()
    await world.minutes(1)
    world.failing = set()
    await world.minutes(1)
    assert world.off() == {3} and world.told == []
    await world.minutes(31, down=("NL",))
    assert world.told == ["hidden"], "the unfinished attempt does not count"


@pytest.mark.asyncio
async def test_a_hiding_that_turns_around_twice_counts_as_one():
    world = World()
    world.failing = {2}
    await world.minutes(33, down=("NL",))
    await world.minutes(1)
    world.failing = set()
    await world.minutes(1, down=("NL",))
    assert world.off() == {1, 2, 3}
    await world.minutes(12)
    assert world.told == ["hidden", "back"]
    await world.minutes(31, down=("NL",))
    assert world.told == ["hidden", "back", "hidden-by-hand"]


@pytest.mark.asyncio
async def test_a_stuck_hiding_that_turns_around_ends_with_a_message():
    world = World()
    world.failing = {2}
    await world.minutes(40, down=("NL",))
    await world.minutes(1)
    world.failing = set()
    await world.minutes(1)
    assert world.off() == {3} and world.told == ["stuck", "back"]


@pytest.mark.asyncio
async def test_a_server_that_dies_while_it_is_put_back_is_hidden_again():
    world = World()
    await world.minutes(31, down=("NL",))
    world.failing = {2}
    await world.minutes(12)
    world.failing = set()
    await world.minutes(1, down=("NL",))
    assert world.off() == {1, 2, 3} and world.told == ["hidden"]


@pytest.mark.asyncio
async def test_a_server_nobody_measures_directly_is_never_hidden():
    world = World()
    for _ in range(60):
        world.now += 60
        await world.tick(Readings({"NL": False, "FI": True}, {"NL": False}, {}, NAMES))
    assert world.changes == [] and world.told == []


def test_readings_from_the_monitor_page():
    page = "\n".join(
        [
            'compono_subscription_fetch_timestamp_seconds{host="x"} 1.79e+09',
            'compono_relay_up{relay="core-1"} 1',
            'compono_relay_up{relay="core-2"} 0',
            'compono_exit_node_connected{address="a",name="LT-Vilnius-Exit-01"} 0',
            'compono_exit_node_connected{address="b",name="LT-Web-Direct"} 1',
            'compono_exit_node_connected{address="c",name="UK-Portsmouth-Exit-01"} 0',
            'compono_relay_upstream_success_ratio{relay="core-1",sni="gb-direct.cdn.x"} 0.2',
            'compono_relay_upstream_success_ratio{relay="core-2",sni="gb-direct.cdn.x"} 1',
            'compono_relay_upstream_success_ratio{relay="core-1",sni="lt-direct.cdn.x"} 1',
            'compono_relay_upstream_success_ratio{relay="core-1",sni="other"} 0',
        ]
    )
    routes = {"🇬🇧 United Kingdom · Белый список": False}
    readings = read_metrics(page, routes, 1.79e9 + 60)
    assert readings.routes == {"UK": False}
    assert readings.names == {"UK": "🇬🇧 United Kingdom"}
    assert readings.connected == {"LT": True, "UK": False}
    assert readings.reachable == {"UK": False, "LT": True}, "a silent relay does not count"
    assert read_metrics(page, routes, 1.79e9 + 600) is None, "a frozen page is no reading"
    assert country_code("→ Check Hosts tab") is None
