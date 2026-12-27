from datetime import timedelta
from enum import Enum
from typing import Optional, cast
from urllib.parse import urlparse, urlunparse
from uuid import UUID

import httpx
from aiogram import Bot
from fluentogram import TranslatorHub
from loguru import logger
from pydantic import ValidationError
from redis.asyncio import Redis
from remnapy import RemnawaveSDK
from remnapy.exceptions import ConflictError, NotFoundError
from remnapy.models import (
    CreateUserRequestDto,
    CreateUserResponseDto,
    GetStatsResponseDto,
    HWIDDeleteRequest,
    HwidUserDeviceDto,
    UpdateUserRequestDto,
    UserResponseDto,
)
from remnapy.models.hwid import HwidDeviceDto
from remnapy.models.webhook import NodeDto

from src.bot.keyboards import get_user_keyboard
from src.core.config import AppConfig
from src.core.constants import DATETIME_FORMAT, IMPORTED_TAG, TIME_1M, TIME_5M
from src.core.enums import (
    RemnaNodeEvent,
    RemnaUserEvent,
    RemnaUserHwidDevicesEvent,
    SubscriptionStatus,
    SystemNotificationType,
    UserNotificationType,
)
from src.core.i18n.keys import ByteUnitKey
from src.core.utils.formatters import (
    format_country_code,
    format_days_to_datetime,
    format_device_count,
    format_gb_to_bytes,
    format_limits_to_plan_type,
    i18n_format_bytes_to_unit,
    i18n_format_device_limit,
    i18n_format_expire_time,
    i18n_format_traffic_limit,
)
from src.core.utils.message_payload import MessagePayload
from src.core.utils.time import datetime_now
from src.core.utils.types import RemnaUserDto
from src.infrastructure.redis import RedisRepository, redis_cache
from src.models.dto import (
    PlanSnapshotDto,
    RemnaSubscriptionDto,
    SubscriptionDto,
    UserDto,
)
from src.models.dto.subscription import BaseSubscriptionDto
from src.services.notification import NotificationService
from src.services.subscription import SubscriptionService
from src.services.user import UserService

from .base import BaseService

BETA_TESTERS_SQUAD_NAME = "Beta Testers"
HYSTERIA_CANARY_NODE_MARKER = "hysteria-canary"
BETA_TESTERS_SQUAD_CACHE_KEY = "cache:internal_squad:beta-testers"


class BetaTesterEnrollmentResult(str, Enum):
    ENROLLED = "ENROLLED"
    ALREADY_ENROLLED = "ALREADY_ENROLLED"
    INELIGIBLE = "INELIGIBLE"


class RemnawaveService(BaseService):
    remnawave: RemnawaveSDK
    user_service: UserService
    subscription_service: SubscriptionService

    def __init__(
        self,
        config: AppConfig,
        bot: Bot,
        redis_client: Redis,
        redis_repository: RedisRepository,
        translator_hub: TranslatorHub,
        #
        remnawave: RemnawaveSDK,
        user_service: UserService,
        subscription_service: SubscriptionService,
        notification_service: NotificationService,
    ) -> None:
        super().__init__(config, bot, redis_client, redis_repository, translator_hub)
        self.remnawave = remnawave
        self.user_service = user_service
        self.subscription_service = subscription_service
        self.notification_service = notification_service

    async def _get_beta_testers_squad_uuid(self) -> UUID:
        cached = await self.redis_client.get(BETA_TESTERS_SQUAD_CACHE_KEY)
        if cached:
            value = cached.decode() if isinstance(cached, bytes) else str(cached)
            return UUID(value)

        response = await self.remnawave.internal_squads.get_internal_squads()
        squad_uuid = next(
            (
                squad.uuid
                for squad in response.internal_squads
                if squad.name.strip().casefold() == BETA_TESTERS_SQUAD_NAME.casefold()
            ),
            None,
        )
        if squad_uuid is None:
            raise ValueError("Remnawave Beta Testers internal squad is not configured")

        await self.redis_client.set(
            BETA_TESTERS_SQUAD_CACHE_KEY,
            str(squad_uuid),
            ex=TIME_5M,
        )
        return squad_uuid

    async def is_beta_tester(self, subscription: Optional[SubscriptionDto]) -> bool:
        if subscription is None:
            return False
        beta_squad = await self._get_beta_testers_squad_uuid()
        return beta_squad in subscription.internal_squads

    async def preserve_beta_tester_squad(
        self,
        current_squads: list[UUID],
        target_squads: list[UUID],
    ) -> list[UUID]:
        squads = list(dict.fromkeys(target_squads))
        beta_squad = await self._get_beta_testers_squad_uuid()
        if beta_squad in current_squads and beta_squad not in squads:
            squads.append(beta_squad)
        return squads

    async def _restart_hysteria_canary_nodes(self) -> None:
        response = await self.remnawave.nodes.get_all_nodes()
        nodes = [
            node
            for node in response.root
            if HYSTERIA_CANARY_NODE_MARKER in node.name.strip().casefold()
        ]
        if not nodes:
            raise ValueError("Remnawave Hysteria canary node is not configured")
        for node in nodes:
            try:
                await self.remnawave.nodes.restart_node(node.uuid)
            except ValidationError as exc:
                errors = exc.errors()
                accepted_restart = (
                    len(errors) == 1
                    and tuple(errors[0].get("loc", ())) == ("eventSent",)
                    and errors[0].get("type") == "missing"
                    and errors[0].get("input") == {"success": True}
                )
                if not accepted_restart:
                    raise
                logger.warning(
                    "Remnawave accepted Hysteria canary restart but returned the "
                    "legacy success-only response"
                )
            logger.info(f"Restarted Hysteria canary node '{node.name}' after beta enrollment")

    @redis_cache(prefix="help:nodes_by_country", ttl=TIME_1M)
    async def get_nodes_by_country(self) -> dict[str, list[bool]]:
        """Country code -> for each enabled exit there, whether the panel is connected to it."""
        nodes = await self.remnawave.nodes.get_all_nodes()
        countries: dict[str, list[bool]] = {}
        for node in nodes.root:
            if node.is_disabled or HYSTERIA_CANARY_NODE_MARKER in node.name.strip().casefold():
                continue
            countries.setdefault(node.country_code.upper(), []).append(node.is_connected)
        return countries

    async def enroll_beta_tester(self, user: UserDto) -> BetaTesterEnrollmentResult:
        subscription = await self.subscription_service.get_current(user.telegram_id)
        if subscription is None or subscription.is_trial or not subscription.is_active:
            return BetaTesterEnrollmentResult.INELIGIBLE

        beta_squad = await self._get_beta_testers_squad_uuid()
        already_enrolled = beta_squad in subscription.internal_squads
        if not already_enrolled:
            subscription.internal_squads = list(
                dict.fromkeys([*subscription.internal_squads, beta_squad])
            )
            updated = await self.subscription_service.update(subscription)
            if updated is None:
                raise ValueError("Billing did not return the updated beta subscription")
            subscription = updated

        await self.updated_user(
            user=user,
            uuid=subscription.user_remna_id,
            subscription=subscription,
            keep_squads=True,
        )
        await self._add_panel_squad(subscription.user_remna_id, beta_squad)
        await self._restart_hysteria_canary_nodes()
        user.current_subscription = subscription

        if already_enrolled:
            return BetaTesterEnrollmentResult.ALREADY_ENROLLED
        return BetaTesterEnrollmentResult.ENROLLED

    async def _add_panel_squad(self, uuid: UUID, squad: UUID) -> None:
        panel_user = await self.remnawave.users.get_user_by_uuid(uuid)
        current = [active.uuid for active in panel_user.active_internal_squads]
        if squad not in current:
            await self.remnawave.users.update_user(
                UpdateUserRequestDto(uuid=uuid, active_internal_squads=[*current, squad])
            )

    def _rewrite_sub_url(self, url: str) -> str:
        domain = self.config.remnawave.sub_public_domain
        if not domain:
            return url
        parsed = urlparse(url)
        return urlunparse(parsed._replace(netloc=domain))

    async def _with_privileged_squad(
        self,
        user: UserDto,
        internal_squads: list[UUID],
    ) -> list[UUID]:
        squads = list(dict.fromkeys(internal_squads))
        if not user.is_privileged:
            return squads

        response = await self.remnawave.internal_squads.get_internal_squads()
        admin_squad = next(
            (
                squad.uuid
                for squad in response.internal_squads
                if squad.name.strip().casefold() == "admin"
            ),
            None,
        )
        if admin_squad is None:
            raise ValueError("Remnawave Admin internal squad is not configured")
        if admin_squad not in squads:
            squads.append(admin_squad)
        return squads

    async def _trigger_relay_sync(self) -> None:
        url = self.config.relay_sync_url
        if not url:
            return
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(f"{url.rstrip('/')}/trigger")
                resp.raise_for_status()
                logger.debug(f"relay-sync trigger: {resp.status_code}")
        except Exception as e:
            logger.warning(f"Failed to trigger relay-sync: {e}")

    async def try_connection(self) -> None:
        response = await self.remnawave.system.get_stats()

        if not isinstance(response, GetStatsResponseDto):
            raise ValueError(f"Invalid response from Remnawave panel: {response}")

    async def create_user(
        self,
        user: UserDto,
        plan: Optional[PlanSnapshotDto] = None,
        subscription: Optional[SubscriptionDto] = None,
        force: bool = False,
    ) -> UserResponseDto:
        if not subscription and not plan:
            raise ValueError("Either 'plan' or 'subscription' must be provided")

        source_squads = (
            subscription.internal_squads if subscription else plan.internal_squads if plan else []
        )
        internal_squads = await self._with_privileged_squad(user, source_squads)

        async def _do_create() -> CreateUserResponseDto:
            if subscription:
                logger.info(
                    f"Creating RemnaUser '{user.remna_name}' "
                    f"from subscription '{subscription.plan.name}'"
                )
                return await self.remnawave.users.create_user(
                    CreateUserRequestDto(
                        uuid=subscription.user_remna_id,
                        expire_at=subscription.expire_at,
                        username=user.remna_name,
                        traffic_limit_bytes=format_gb_to_bytes(subscription.traffic_limit),
                        traffic_limit_strategy=subscription.traffic_limit_strategy,
                        description=user.remna_description,
                        tag=subscription.tag,
                        telegram_id=user.telegram_id,
                        hwid_device_limit=format_device_count(subscription.device_limit),
                        active_internal_squads=internal_squads,
                        external_squad_uuid=subscription.external_squad,
                    )
                )

            if plan:
                logger.info(f"Creating RemnaUser '{user.telegram_id}' from plan '{plan.name}'")
                return await self.remnawave.users.create_user(
                    CreateUserRequestDto(
                        expire_at=format_days_to_datetime(plan.duration),
                        username=user.remna_name,
                        traffic_limit_bytes=format_gb_to_bytes(plan.traffic_limit),
                        traffic_limit_strategy=plan.traffic_limit_strategy,
                        description=user.remna_description,
                        tag=plan.tag,
                        telegram_id=user.telegram_id,
                        hwid_device_limit=format_device_count(plan.device_limit),
                        active_internal_squads=internal_squads,
                        external_squad_uuid=plan.external_squad,
                    )
                )

            raise ValueError("Either 'plan' or 'subscription' must be provided")

        try:
            created = await _do_create()

        except ConflictError:
            if not force:
                raise

            logger.warning(
                f"User '{user.remna_name}' already exists. Force flag enabled, "
                f"removing and recreating"
            )

            old_remna_user = await self.remnawave.users.get_user_by_username(user.remna_name)
            await self.remnawave.users.delete_user(old_remna_user.uuid)
            created = await _do_create()

        logger.info(f"RemnaUser '{created.username}' created successfully")
        await self._trigger_relay_sync()
        created.subscription_url = self._rewrite_sub_url(created.subscription_url)
        return created

    async def updated_user(
        self,
        user: UserDto,
        uuid: UUID,
        plan: Optional[PlanSnapshotDto] = None,
        subscription: Optional[SubscriptionDto] = None,
        reset_traffic: bool = False,
        keep_squads: bool = False,
    ) -> UserResponseDto:
        if subscription:
            logger.info(
                f"Updating RemnaUser '{user.telegram_id}' from subscription '{subscription.id}'"
            )
            status = (
                SubscriptionStatus.DISABLED
                if subscription.status == SubscriptionStatus.DISABLED
                else SubscriptionStatus.ACTIVE
            )
            traffic_limit = subscription.traffic_limit
            device_limit = subscription.device_limit
            internal_squads = subscription.internal_squads
            external_squad = subscription.external_squad
            expire_at = subscription.expire_at
            tag = subscription.tag
            strategy = subscription.traffic_limit_strategy

        elif plan:
            logger.info(f"Updating RemnaUser '{user.telegram_id}' from plan '{plan.name}'")
            status = SubscriptionStatus.ACTIVE
            traffic_limit = plan.traffic_limit
            device_limit = plan.device_limit
            internal_squads = plan.internal_squads
            external_squad = plan.external_squad
            expire_at = format_days_to_datetime(plan.duration)
            tag = plan.tag
            strategy = plan.traffic_limit_strategy
        else:
            raise ValueError("Either 'plan' or 'subscription' must be provided")

        # COM-228: for a while after a plan loses servers the panel keeps the old
        # squads of paying customers, while billing already stores the new ones.
        squads = (
            {}
            if keep_squads
            else {
                "active_internal_squads": await self._with_privileged_squad(user, internal_squads)
            }
        )

        updated_user = await self.remnawave.users.update_user(
            UpdateUserRequestDto(
                uuid=uuid,
                **squads,
                external_squad_uuid=external_squad,
                description=user.remna_description,
                tag=tag,
                expire_at=expire_at,
                hwid_device_limit=format_device_count(device_limit),
                status=status,
                telegram_id=user.telegram_id,
                traffic_limit_bytes=format_gb_to_bytes(traffic_limit),
                traffic_limit_strategy=strategy,
            )
        )

        if reset_traffic:
            await self.remnawave.users.reset_user_traffic(uuid)
            logger.info(f"Traffic reset for RemnaUser '{user.telegram_id}'")

        logger.info(f"RemnaUser '{user.telegram_id}' updated successfully")
        await self._trigger_relay_sync()
        updated_user.subscription_url = self._rewrite_sub_url(updated_user.subscription_url)
        return updated_user

    async def delete_user(self, user: UserDto) -> bool:
        logger.info(f"Deleting RemnaUser '{user.telegram_id}'")

        if not user.current_subscription:
            logger.warning(f"No current subscription for user '{user.telegram_id}'")

            users_result = await self.remnawave.users.get_users_by_telegram_id(
                telegram_id=str(user.telegram_id)
            )

            if not users_result:
                return False

            uuid = users_result[0].uuid
        else:
            uuid = user.current_subscription.user_remna_id

        result = await self.remnawave.users.delete_user(uuid)

        if result.is_deleted:
            logger.info(f"RemnaUser '{user.telegram_id}' deleted successfully")
        else:
            logger.warning(f"RemnaUser '{user.telegram_id}' deletion failed")

        return result.is_deleted

    async def get_devices_user(
        self, user: UserDto, *, subscription: Optional[BaseSubscriptionDto] = None
    ) -> list[HwidDeviceDto]:
        logger.info(f"Fetching devices for RemnaUser '{user.telegram_id}'")

        subscription = subscription or user.current_subscription
        if not subscription:
            logger.warning(f"No subscription found for user '{user.telegram_id}'")
            return []

        result = await self.remnawave.hwid.get_hwid_user(subscription.user_remna_id)

        if result.total:
            logger.info(f"Found '{result.total}' device(s) for RemnaUser '{user.telegram_id}'")
            return result.devices

        logger.info(f"No devices found for RemnaUser '{user.telegram_id}'")
        return []

    async def delete_device(self, user: UserDto, hwid: str) -> Optional[int]:
        logger.info(f"Deleting device '{hwid}' for RemnaUser '{user.telegram_id}'")

        if not user.current_subscription:
            logger.warning(f"No subscription found for user '{user.telegram_id}'")
            return None

        result = await self.remnawave.hwid.delete_hwid_to_user(
            HWIDDeleteRequest(
                user_uuid=user.current_subscription.user_remna_id,
                hwid=hwid,
            )
        )

        logger.info(f"Deleted device '{hwid}' for RemnaUser '{user.telegram_id}'")
        return result.total

    async def get_user(self, uuid: UUID) -> Optional[UserResponseDto]:
        logger.info(f"Fetching RemnaUser '{uuid}'")
        try:
            remna_user = await self.remnawave.users.get_user_by_uuid(uuid)
        except NotFoundError:
            logger.warning(f"RemnaUser '{uuid}' not found")
            return None

        logger.info(f"RemnaUser '{remna_user.telegram_id}' fetched successfully")
        return remna_user

    async def get_subscription_url(self, uuid: UUID) -> Optional[str]:
        remna_user = await self.get_user(uuid)

        if remna_user is None:
            logger.warning(f"RemnaUser '{uuid}' has not subscription url")
            return None

        return self._rewrite_sub_url(remna_user.subscription_url)

    async def sync_user(self, remna_user: RemnaUserDto, creating: bool = True) -> None:
        if not remna_user.telegram_id:
            logger.warning(f"Skipping sync for '{remna_user.username}', missing 'telegram_id'")
            return

        user = await self.user_service.get(telegram_id=remna_user.telegram_id)

        if not user and creating:
            logger.debug(f"User '{remna_user.telegram_id}' not found in bot, creating new user")
            user = await self.user_service.create_from_panel(remna_user)

        user = cast(UserDto, user)
        subscription = await self.subscription_service.get_current(telegram_id=user.telegram_id)
        remna_subscription = RemnaSubscriptionDto.from_remna_user(remna_user)

        if not remna_subscription.url:
            remna_subscription.url = await self.get_subscription_url(remna_user.uuid)  # type: ignore[assignment]
        else:
            remna_subscription.url = self._rewrite_sub_url(remna_subscription.url)

        if not subscription:
            logger.info(f"No subscription found for '{user.telegram_id}', creating")

            temp_plan = PlanSnapshotDto(
                id=-1,
                name=IMPORTED_TAG,
                tag=remna_subscription.tag,
                type=format_limits_to_plan_type(
                    remna_subscription.traffic_limit,
                    remna_subscription.device_limit,
                ),
                traffic_limit=remna_subscription.traffic_limit,
                device_limit=remna_subscription.device_limit,
                duration=-1,
                traffic_limit_strategy=remna_subscription.traffic_limit_strategy,
                internal_squads=remna_subscription.internal_squads,
                external_squad=remna_subscription.external_squad,
            )

            expired = remna_user.expire_at and remna_user.expire_at < datetime_now()
            status = SubscriptionStatus.EXPIRED if expired else remna_user.status

            subscription = SubscriptionDto(
                user_remna_id=remna_user.uuid,
                status=status,
                traffic_limit=temp_plan.traffic_limit,
                device_limit=temp_plan.device_limit,
                traffic_limit_strategy=temp_plan.traffic_limit_strategy,
                tag=temp_plan.tag,
                internal_squads=remna_subscription.internal_squads,
                external_squad=remna_subscription.external_squad,
                expire_at=remna_user.expire_at,
                url=remna_subscription.url,
                plan=temp_plan,
            )

            await self.subscription_service.create(user, subscription)
            logger.info(f"Subscription created for '{user.telegram_id}'")

        else:
            logger.info(f"Synchronizing subscription for '{user.telegram_id}'")
            subscription = SubscriptionService.apply_sync(
                target=subscription,
                source=remna_subscription,
            )
            await self.subscription_service.update(subscription)
            logger.info(f"Subscription updated for '{user.telegram_id}'")

        logger.info(f"Sync completed for user '{remna_user.telegram_id}'")

    #

    async def handle_user_event(self, event: str, remna_user: RemnaUserDto) -> None:  # noqa: C901
        from src.infrastructure.taskiq.tasks.notifications import (  # noqa: PLC0415
            send_subscription_expire_notification_task,
            send_subscription_limited_notification_task,
        )
        from src.infrastructure.taskiq.tasks.subscriptions import (  # noqa: PLC0415
            delete_current_subscription_task,
            update_status_current_subscription_task,
        )

        logger.info(f"Received event '{event}' for RemnaUser '{remna_user.telegram_id}'")

        if not remna_user.telegram_id:
            logger.debug(f"Skipping RemnaUser '{remna_user.username}': telegram_id is empty")
            return

        if event == RemnaUserEvent.CREATED:
            if remna_user.tag != IMPORTED_TAG:
                logger.debug(
                    f"Created RemnaUser '{remna_user.telegram_id}' "
                    f"is not tagged as '{IMPORTED_TAG}', skipping sync"
                )
            else:
                await self.sync_user(remna_user)
            return

        user = await self.user_service.get(telegram_id=remna_user.telegram_id)

        if not user:
            logger.warning(f"No local user found for telegram_id '{remna_user.telegram_id}'")
            return

        i18n_kwargs = {
            "is_trial": False,
            "user_id": str(user.telegram_id),
            "user_name": user.name,
            "username": user.username or False,
            "subscription_id": str(remna_user.uuid),
            "subscription_status": remna_user.status,
            "traffic_used": i18n_format_bytes_to_unit(
                remna_user.used_traffic_bytes,
                min_unit=ByteUnitKey.MEGABYTE,
            ),
            "traffic_limit": (
                i18n_format_bytes_to_unit(remna_user.traffic_limit_bytes)
                if remna_user.traffic_limit_bytes > 0
                else i18n_format_traffic_limit(-1)
            ),
            "device_limit": (
                i18n_format_device_limit(remna_user.hwid_device_limit)
                if remna_user.hwid_device_limit
                else i18n_format_device_limit(-1)
            ),
            "expire_time": i18n_format_expire_time(remna_user.expire_at),
        }

        if event == RemnaUserEvent.MODIFIED:
            logger.debug(f"RemnaUser '{remna_user.telegram_id}' modified")
            await self.sync_user(remna_user, creating=False)

        elif event == RemnaUserEvent.DELETED:
            logger.debug(f"RemnaUser '{remna_user.telegram_id}' deleted")
            await delete_current_subscription_task.kiq(remna_user)

        elif event in {
            RemnaUserEvent.REVOKED,
            RemnaUserEvent.ENABLED,
            RemnaUserEvent.DISABLED,
            RemnaUserEvent.LIMITED,
            RemnaUserEvent.EXPIRED,
        }:
            logger.debug(
                f"RemnaUser '{remna_user.telegram_id}' status changed to '{remna_user.status}'"
            )
            await update_status_current_subscription_task.kiq(
                user_telegram_id=remna_user.telegram_id,
                status=SubscriptionStatus(remna_user.status),
            )
            if event == RemnaUserEvent.LIMITED:
                await send_subscription_limited_notification_task.kiq(
                    remna_user=remna_user,
                    i18n_kwargs=i18n_kwargs,
                )
            elif event == RemnaUserEvent.EXPIRED:
                if remna_user.expire_at + timedelta(days=3) < datetime_now():
                    logger.debug(
                        f"Subscription for RemnaUser '{user.telegram_id}' expired more than "
                        "3 days ago, skipping - most likely an imported user"
                    )
                    return

                await send_subscription_expire_notification_task.kiq(
                    remna_user=remna_user,
                    ntf_type=UserNotificationType.EXPIRED,
                    i18n_kwargs=i18n_kwargs,
                )

        elif event == RemnaUserEvent.FIRST_CONNECTED:
            logger.debug(f"RemnaUser '{remna_user.telegram_id}' connected for the first time")
            await self.notification_service.system_notify(
                ntf_type=SystemNotificationType.USER_FIRST_CONNECTED,
                payload=MessagePayload.not_deleted(
                    i18n_key="ntf-event-user-first-connected",
                    i18n_kwargs=i18n_kwargs,
                    reply_markup=get_user_keyboard(user.telegram_id),
                ),
            )

        elif event in {
            RemnaUserEvent.EXPIRES_IN_72_HOURS,
            RemnaUserEvent.EXPIRES_IN_48_HOURS,
            RemnaUserEvent.EXPIRES_IN_24_HOURS,
            RemnaUserEvent.EXPIRED_24_HOURS_AGO,
        }:
            logger.debug(
                f"Sending expiration notification for RemnaUser '{remna_user.telegram_id}'"
            )
            expire_map = {
                RemnaUserEvent.EXPIRES_IN_72_HOURS: UserNotificationType.EXPIRES_IN_3_DAYS,
                RemnaUserEvent.EXPIRES_IN_48_HOURS: UserNotificationType.EXPIRES_IN_2_DAYS,
                RemnaUserEvent.EXPIRES_IN_24_HOURS: UserNotificationType.EXPIRES_IN_1_DAYS,
                RemnaUserEvent.EXPIRED_24_HOURS_AGO: UserNotificationType.EXPIRED_1_DAY_AGO,
            }
            await send_subscription_expire_notification_task.kiq(
                remna_user=remna_user,
                ntf_type=expire_map[RemnaUserEvent(event)],
                i18n_kwargs=i18n_kwargs,
            )
        else:
            logger.warning(f"Unhandled user event '{event}' for '{remna_user.telegram_id}'")

    async def handle_device_event(
        self,
        event: str,
        remna_user: RemnaUserDto,
        device: HwidUserDeviceDto,
    ) -> None:
        logger.info(f"Received device event '{event}' for RemnaUser '{remna_user.telegram_id}'")

        if not remna_user.telegram_id:
            logger.debug(f"Skipping RemnaUser '{remna_user.username}': telegram_id is empty")
            return

        user = await self.user_service.get(telegram_id=remna_user.telegram_id)

        if not user:
            logger.warning(f"No local user found for telegram_id '{remna_user.telegram_id}'")
            return

        if event == RemnaUserHwidDevicesEvent.ADDED:
            logger.debug(f"Device '{device.hwid}' added for RemnaUser '{remna_user.telegram_id}'")
            i18n_key = "ntf-event-user-hwid-added"

        elif event == RemnaUserHwidDevicesEvent.DELETED:
            logger.debug(f"Device '{device.hwid}' deleted for RemnaUser '{remna_user.telegram_id}'")
            i18n_key = "ntf-event-user-hwid-deleted"

        else:
            logger.warning(
                f"Unhandled device event '{event}' for RemnaUser '{remna_user.telegram_id}'"
            )
            return

        await self.notification_service.system_notify(
            ntf_type=SystemNotificationType.USER_HWID,
            payload=MessagePayload.not_deleted(
                i18n_key=i18n_key,
                i18n_kwargs={
                    "user_id": str(user.telegram_id),
                    "user_name": user.name,
                    "username": user.username or False,
                    "hwid": device.hwid,
                    "platform": device.platform,
                    "device_model": device.device_model,
                    "os_version": device.os_version,
                    "user_agent": device.user_agent,
                },
                reply_markup=get_user_keyboard(user.telegram_id),
            ),
        )

    async def handle_node_event(self, event: str, node: NodeDto) -> None:
        logger.info(f"Received node event '{event}' for node '{node.name}'")

        if event == RemnaNodeEvent.CONNECTION_LOST:
            logger.warning(f"Connection lost for node '{node.name}'")
            i18n_key = "ntf-event-node-connection-lost"

        elif event == RemnaNodeEvent.CONNECTION_RESTORED:
            logger.info(f"Connection restored for node '{node.name}'")
            i18n_key = "ntf-event-node-connection-restored"

        elif event == RemnaNodeEvent.TRAFFIC_NOTIFY:
            # TODO: Temporarily shutting down the node (and plans?) before the traffic is reset
            logger.debug(f"Traffic threshold reached on node '{node.name}'")
            i18n_key = "ntf-event-node-traffic"

        else:
            logger.warning(f"Unhandled node event '{event}' for node '{node.name}'")
            return

        await self.notification_service.system_notify(
            ntf_type=SystemNotificationType.NODE_STATUS,
            payload=MessagePayload.not_deleted(
                i18n_key=i18n_key,
                i18n_kwargs={
                    "country": format_country_code(code=node.country_code),
                    "name": node.name,
                    "address": node.address,
                    "port": str(node.port),
                    "traffic_used": i18n_format_bytes_to_unit(node.traffic_used_bytes),
                    "traffic_limit": i18n_format_bytes_to_unit(node.traffic_limit_bytes),
                    "last_status_message": node.last_status_message or False,
                    "last_status_change": node.last_status_change.strftime(DATETIME_FORMAT)
                    if node.last_status_change
                    else False,
                },
            ),
        )
