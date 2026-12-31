"""HTTP client for the compono-billing Go service.

Calls the internal API endpoints that are protected by X-Internal-Secret
header authentication. All methods are async and use httpx.AsyncClient.
"""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

import httpx
from loguru import logger

from src.core.enums import WebLinkClaim
from src.core.utils.time import to_rfc3339_utc

from .models import (
    BillingCustomer,
    BillingFunnelStats,
    BillingPaymentGateway,
    BillingPaymentResult,
    BillingPersonalProxies,
    BillingPlan,
    BillingPlanTerms,
    BillingPriceDetails,
    BillingPromocode,
    BillingReferral,
    BillingReferralReward,
    BillingServerGraceEnding,
    BillingSettings,
    BillingStatistics,
    BillingSubscription,
    BillingTGProxy,
    BillingTransaction,
    BillingUpcomingPrice,
    BillingUser,
    BillingUserReminder,
)


class BillingClientError(Exception):
    """Raised when the billing API returns an error."""

    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        self.message = message
        super().__init__(f"Billing API error {status_code}: {message}")


class BillingClient:
    """Async HTTP client for the compono-billing internal API."""

    def __init__(
        self,
        base_url: str,
        internal_secret: str,
        timeout: float = 10.0,
        direct_base_url: str = "",
        direct_internal_secret: str = "",
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._internal_secret = internal_secret
        self._timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None
        self._direct_base_url = direct_base_url.rstrip("/")
        self._direct_internal_secret = direct_internal_secret or internal_secret
        self._direct_client: Optional[httpx.AsyncClient] = None

    @property
    def _base_path(self) -> str:
        return f"{self.base_url}/api/v1/internal"

    def _headers(self) -> dict[str, str]:
        return {
            "X-Internal-Secret": self._internal_secret,
            "Content-Type": "application/json",
        }

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=self._timeout,
                headers=self._headers(),
            )
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()
        if self._direct_client and not self._direct_client.is_closed:
            await self._direct_client.aclose()

    async def _direct_request(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        params: Optional[dict[str, Any]] = None,
    ) -> Any:
        """Call billing itself for endpoints compono-api does not proxy (user reminders)."""
        if not self._direct_base_url:
            return await self._request(method, path, json=json, params=params)

        if self._direct_client is None or self._direct_client.is_closed:
            self._direct_client = httpx.AsyncClient(
                timeout=self._timeout,
                headers={
                    "X-Internal-Secret": self._direct_internal_secret,
                    "Content-Type": "application/json",
                },
            )
        url = f"{self._direct_base_url}/api/v1/internal{path}"
        try:
            response = await self._direct_client.request(method, url, json=json, params=params)
        except httpx.HTTPError as e:
            logger.error(f"Billing direct request failed: {method} {path} - {e}")
            raise BillingClientError(0, str(e)) from e
        if response.status_code >= 400:
            logger.error(
                f"Billing direct error: {method} {path} -> {response.status_code}: {response.text}"
            )
            raise BillingClientError(response.status_code, response.text)
        return response.json()

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        params: Optional[dict[str, Any]] = None,
    ) -> Any:
        client = await self._get_client()
        url = f"{self._base_path}{path}"

        try:
            response = await client.request(method, url, json=json, params=params)
        except httpx.HTTPError as e:
            logger.error(f"Billing API request failed: {method} {path} - {e}")
            raise BillingClientError(0, str(e)) from e

        if response.status_code >= 400:
            error_body = response.text
            try:
                error_data = response.json()
                error_body = error_data.get("error", error_body)
            except Exception:
                pass
            logger.error(
                f"Billing API error: {method} {path} -> {response.status_code}: {error_body}"
            )
            raise BillingClientError(response.status_code, error_body)

        if response.status_code == 204:
            return None

        return response.json()

    async def _get(self, path: str, **kwargs: Any) -> Any:
        return await self._request("GET", path, **kwargs)

    async def _post(self, path: str, **kwargs: Any) -> Any:
        return await self._request("POST", path, **kwargs)

    async def _put(self, path: str, **kwargs: Any) -> Any:
        return await self._request("PUT", path, **kwargs)

    async def _delete(self, path: str, **kwargs: Any) -> Any:
        return await self._request("DELETE", path, **kwargs)

    # ------------------------------------------------------------------ #
    # Plans
    # ------------------------------------------------------------------ #

    async def list_plans(self) -> list[BillingPlan]:
        data = await self._get("/plans")
        return [BillingPlan.model_validate(p) for p in (data or [])]

    async def list_upcoming_prices(self) -> list[BillingUpcomingPrice]:
        """Price changes that have not started yet."""
        data = await self._direct_request("GET", "/plans/upcoming-prices")
        return [BillingUpcomingPrice.model_validate(p) for p in (data or [])]

    async def get_plan_terms(
        self, telegram_id: int, plan_id: Optional[int] = None, days: Optional[int] = None
    ) -> BillingPlanTerms:
        params = {"plan_id": plan_id, "days": days} if plan_id is not None else None
        data = await self._direct_request(
            "GET", f"/subscription/{telegram_id}/plan-terms", params=params
        )
        return BillingPlanTerms.model_validate(data)

    async def list_ending_server_grace(self, days: int) -> list[BillingServerGraceEnding]:
        """Bot customers who lose servers within so many days while still subscribed."""
        data = await self._direct_request("GET", "/server-grace/ending", params={"days": days})
        return [BillingServerGraceEnding.model_validate(e) for e in (data or [])]

    async def get_plan(self, plan_id: int) -> Optional[BillingPlan]:
        data = await self._get(f"/plans/{plan_id}")
        return BillingPlan.model_validate(data) if data else None

    async def get_plan_by_name(self, name: str) -> Optional[BillingPlan]:
        try:
            data = await self._get("/plans/by-name", params={"name": name})
            return BillingPlan.model_validate(data) if data else None
        except BillingClientError as e:
            if e.status_code == 404:
                return None
            raise

    async def get_trial_plan(self) -> Optional[BillingPlan]:
        data = await self._get("/plans/trial")
        return BillingPlan.model_validate(data) if data else None

    async def get_available_plans(self, telegram_id: int) -> list[BillingPlan]:
        data = await self._get("/plans/available", params={"telegram_id": str(telegram_id)})
        return [BillingPlan.model_validate(p) for p in (data or [])]

    async def get_allowed_plans(self) -> list[BillingPlan]:
        data = await self._get("/plans/allowed")
        return [BillingPlan.model_validate(p) for p in (data or [])]

    async def create_plan(self, plan_data: dict[str, Any]) -> BillingPlan:
        data = await self._post("/plans", json=plan_data)
        return BillingPlan.model_validate(data)

    async def update_plan(self, plan_data: dict[str, Any]) -> BillingPlan:
        data = await self._put("/plans", json=plan_data)
        return BillingPlan.model_validate(data)

    async def delete_plan(self, plan_id: int) -> bool:
        await self._delete(f"/plans/{plan_id}")
        return True

    async def move_plan_up(self, plan_id: int) -> bool:
        await self._post(f"/plans/{plan_id}/move-up")
        return True

    # ------------------------------------------------------------------ #
    # Subscriptions
    # ------------------------------------------------------------------ #

    async def get_current_subscription(self, telegram_id: int) -> Optional[BillingSubscription]:
        data = await self._get(f"/subscription/{telegram_id}/current")
        return BillingSubscription.model_validate(data) if data else None

    async def has_used_trial(self, telegram_id: int) -> bool:
        data = await self._get(f"/subscription/{telegram_id}/trial-used")
        return data.get("used", False) if data else False

    async def link_subscription(self, telegram_id: int, subscription_token: str) -> None:
        await self._post(
            "/subscription/link",
            json={
                "telegram_id": telegram_id,
                "subscription_token": subscription_token,
            },
        )

    async def create_trial_subscription(self, telegram_id: int, plan_id: int) -> None:
        await self._post(
            "/subscription/create-trial",
            json={
                "telegram_id": telegram_id,
                "plan_id": plan_id,
            },
        )

    async def delete_subscription(self, telegram_id: int, subscription_id: int) -> None:
        await self._post(
            "/subscription/delete",
            json={
                "telegram_id": telegram_id,
                "subscription_id": subscription_id,
            },
        )

    # ------------------------------------------------------------------ #
    # Transactions
    # ------------------------------------------------------------------ #

    async def create_transaction(
        self, telegram_id: int, transaction_data: dict[str, Any]
    ) -> BillingTransaction:
        data = await self._post(
            "/transactions",
            json={
                "telegram_id": telegram_id,
                **transaction_data,
            },
        )
        return BillingTransaction.model_validate(data)

    async def list_transactions(self, telegram_id: int) -> list[BillingTransaction]:
        data = await self._get(f"/transactions/{telegram_id}")
        return [BillingTransaction.model_validate(t) for t in (data or [])]

    async def get_transaction(self, payment_id: UUID) -> Optional[BillingTransaction]:
        try:
            data = await self._get(f"/transactions/detail/{payment_id}")
            return BillingTransaction.model_validate(data) if data else None
        except BillingClientError as e:
            if e.status_code == 404:
                return None
            raise

    async def list_all_transactions(self) -> list[BillingTransaction]:
        data = await self._get("/transactions/stats")
        if isinstance(data, list):
            return [BillingTransaction.model_validate(t) for t in data]
        return []

    async def list_transactions_by_status(self, status: str) -> list[BillingTransaction]:
        data = await self._get("/transactions/by-status", params={"status": status})
        return [BillingTransaction.model_validate(t) for t in (data or [])]

    async def transition_transaction_status(
        self, payment_id: UUID, from_status: str, to_status: str
    ) -> Optional[BillingTransaction]:
        try:
            data = await self._put(
                f"/transactions/{payment_id}/transition",
                json={
                    "from_status": from_status,
                    "to_status": to_status,
                },
            )
            return BillingTransaction.model_validate(data) if data else None
        except BillingClientError as e:
            if e.status_code == 404 or e.status_code == 409:
                return None
            raise

    async def count_transactions(self) -> dict[str, Any]:
        data = await self._get("/transactions/count")
        return data if isinstance(data, dict) else {}

    # ------------------------------------------------------------------ #
    # Payments
    # ------------------------------------------------------------------ #

    async def create_payment(
        self,
        telegram_id: int,
        plan_id: int,
        duration_days: int,
        currency: str,
        gateway_type: str,
        purchase_type: str,
        is_test: bool = False,
        promocode_id: Optional[int] = None,
        gateway_metadata: Optional[dict[str, Any]] = None,
        experiment: Optional[dict[str, Any]] = None,
        channel_discount: Optional[dict[str, Any]] = None,
    ) -> BillingPaymentResult:
        payload: dict[str, Any] = {
            "telegram_id": telegram_id,
            "plan_id": plan_id,
            "duration_days": duration_days,
            "currency": currency,
            "gateway_type": gateway_type,
            "purchase_type": purchase_type,
            "is_test": is_test,
        }
        if promocode_id is not None:
            payload["promocode_id"] = promocode_id
        if gateway_metadata is not None:
            payload["gateway_metadata"] = gateway_metadata
        if experiment is not None:
            payload["experiment"] = experiment
        if channel_discount is not None:
            payload["channel_discount"] = channel_discount

        data = await self._post("/payment/create", json=payload)
        return BillingPaymentResult.model_validate(data)

    async def handle_free_payment(self, payment_id: UUID) -> None:
        await self._post("/payment/handle-free", json={"payment_id": str(payment_id)})

    async def refund_payment(self, payment_id: UUID, reason: str) -> None:
        await self._direct_request(
            "POST", "/payments/refund", json={"payment_id": str(payment_id), "reason": reason}
        )

    async def claim_web_order(self, telegram_id: int, claim_token: str) -> WebLinkClaim:
        try:
            await self._direct_request(
                "POST",
                "/web-order/claim",
                json={"telegram_id": telegram_id, "claim_token": claim_token},
            )
        except BillingClientError as e:
            if e.status_code == 404 and "claim_not_found" in e.message:
                return WebLinkClaim.NOT_FOUND
            if e.status_code == 409 and "already_claimed" in e.message:
                return WebLinkClaim.ALREADY_CLAIMED
            if e.status_code == 409 and "active_subscription" in e.message:
                return WebLinkClaim.ACTIVE_SUBSCRIPTION
            if e.status_code == 409 and "email_unconfirmed" in e.message:
                return WebLinkClaim.EMAIL_UNCONFIRMED
            return WebLinkClaim.FAILED
        return WebLinkClaim.LINKED

    async def confirm_ton_payment(self, payment_id: str) -> str:
        data = await self._post("/payments/ton/confirm", json={"payment_id": payment_id})
        status = data.get("status") if isinstance(data, dict) else None
        return status if isinstance(status, str) else "pending"

    # ------------------------------------------------------------------ #
    # Promocodes
    # ------------------------------------------------------------------ #

    async def list_promocodes(self) -> list[BillingPromocode]:
        data = await self._get("/promocodes")
        return [BillingPromocode.model_validate(p) for p in (data or [])]

    async def get_promocode(self, promocode_id: int) -> Optional[BillingPromocode]:
        try:
            data = await self._get(f"/promocodes/{promocode_id}")
            return BillingPromocode.model_validate(data) if data else None
        except BillingClientError as e:
            if e.status_code == 404:
                return None
            raise

    async def get_promocode_by_code(self, code: str) -> Optional[BillingPromocode]:
        try:
            data = await self._get("/promocodes/by-code", params={"code": code})
            return BillingPromocode.model_validate(data) if data else None
        except BillingClientError as e:
            if e.status_code == 404:
                return None
            raise

    async def create_promocode(self, promo_data: dict[str, Any]) -> BillingPromocode:
        data = await self._post("/promocodes", json=promo_data)
        return BillingPromocode.model_validate(data)

    async def update_promocode(self, promo_data: dict[str, Any]) -> BillingPromocode:
        data = await self._put("/promocodes", json=promo_data)
        return BillingPromocode.model_validate(data)

    async def delete_promocode(self, promocode_id: int) -> bool:
        await self._delete("/promocodes", json={"id": promocode_id})
        return True

    async def activate_promocode(self, code: str, telegram_id: int) -> None:
        await self._post(
            "/promocode/activate",
            json={
                "code": code,
                "telegram_id": telegram_id,
            },
        )

    async def validate_promocode(self, code: str) -> Optional[dict[str, Any]]:
        """Validate a promocode via the public endpoint."""
        client = await self._get_client()
        url = f"{self.base_url}/api/v1/promocode/validate"
        response = await client.post(url, json={"code": code})
        if response.status_code >= 400:
            return None
        return response.json()

    # ------------------------------------------------------------------ #
    # Users
    # ------------------------------------------------------------------ #

    async def get_user(self, telegram_id: int) -> Optional[BillingUser]:
        data = await self._get(f"/users/{telegram_id}")
        return BillingUser.model_validate(data) if data else None

    async def create_user(self, user_data: dict[str, Any]) -> BillingUser:
        data = await self._post("/users", json=user_data)
        return BillingUser.model_validate(data)

    async def update_user(self, telegram_id: int, user_data: dict[str, Any]) -> BillingUser:
        data = await self._put(f"/users/{telegram_id}", json=user_data)
        return BillingUser.model_validate(data)

    async def delete_user(self, telegram_id: int) -> None:
        await self._delete(f"/users/{telegram_id}")

    async def list_users_by_role(self, role: str) -> list[BillingUser]:
        data = await self._get(f"/users?role={role}")
        if isinstance(data, list):
            return [BillingUser.model_validate(u) for u in data]
        return []

    async def count_users(self) -> int:
        data = await self._get("/users")
        if isinstance(data, dict):
            return data.get("count", 0)
        return 0

    async def get_user_by_referral_code(self, code: str) -> Optional[BillingUser]:
        data = await self._get(f"/users/by-referral-code?code={code}")
        return BillingUser.model_validate(data) if data else None

    # ------------------------------------------------------------------ #
    # Transactions (extended)
    # ------------------------------------------------------------------ #

    async def get_transaction_stats(self) -> dict[str, int]:
        data = await self._get("/transactions/stats")
        return data if isinstance(data, dict) else {}

    # ------------------------------------------------------------------ #
    # Subscriptions (extended)
    # ------------------------------------------------------------------ #

    async def list_subscriptions_by_user(self, telegram_id: int) -> list[BillingSubscription]:
        data = await self._get(f"/subscriptions?telegram_id={telegram_id}")
        if isinstance(data, list):
            return [BillingSubscription.model_validate(s) for s in data]
        return []

    async def create_subscription(self, subscription_data: dict[str, Any]) -> BillingSubscription:
        data = await self._post("/subscriptions", json=subscription_data)
        return BillingSubscription.model_validate(data)

    async def update_subscription(
        self,
        subscription_id: int,
        subscription_data: dict[str, Any],
    ) -> BillingSubscription:
        data = await self._put(f"/subscriptions/{subscription_id}", json=subscription_data)
        return BillingSubscription.model_validate(data)

    async def get_subscription(self, subscription_id: int) -> Optional[BillingSubscription]:
        try:
            data = await self._get(f"/subscriptions/{subscription_id}")
            return BillingSubscription.model_validate(data) if data else None
        except BillingClientError as e:
            if e.status_code == 404:
                return None
            raise

    async def list_all_subscriptions(self) -> list[BillingSubscription]:
        data = await self._get("/subscriptions")
        if isinstance(data, list):
            return [BillingSubscription.model_validate(s) for s in data]
        return []

    # ------------------------------------------------------------------ #
    # Referrals (extended)
    # ------------------------------------------------------------------ #

    async def get_referral_stats(self, telegram_id: int) -> dict[str, Any]:
        data = await self._get(f"/referral/{telegram_id}/stats")
        return data if isinstance(data, dict) else {}

    async def list_referral_rewards(self, telegram_id: int) -> list[BillingReferralReward]:
        data = await self._get(f"/referral/{telegram_id}/rewards")
        return [BillingReferralReward.model_validate(r) for r in (data or [])]

    # ------------------------------------------------------------------ #
    # Customers
    # ------------------------------------------------------------------ #

    async def get_customer_by_id(self, customer_id: int) -> Optional[BillingCustomer]:
        try:
            data = await self._get(f"/customers/{customer_id}")
            return BillingCustomer.model_validate(data) if data else None
        except BillingClientError as e:
            if e.status_code == 404:
                return None
            raise

    async def get_customer_by_email(self, email: str) -> Optional[BillingCustomer]:
        try:
            data = await self._get("/customers/by-email", params={"email": email})
            return BillingCustomer.model_validate(data) if data else None
        except BillingClientError as e:
            if e.status_code == 404:
                return None
            raise

    async def get_or_create_customer_by_telegram_id(self, telegram_id: int) -> BillingCustomer:
        data = await self._post(
            "/customers/get-or-create",
            json={
                "telegram_id": telegram_id,
            },
        )
        return BillingCustomer.model_validate(data)

    async def update_customer(self, customer_id: int, **kwargs: Any) -> BillingCustomer:
        data = await self._put(f"/customers/{customer_id}", json=kwargs)
        return BillingCustomer.model_validate(data)

    # ------------------------------------------------------------------ #
    # Settings
    # ------------------------------------------------------------------ #

    async def get_settings(self) -> BillingSettings:
        data = await self._get("/settings")
        return BillingSettings.model_validate(data)

    async def update_settings(self, settings_data: dict[str, Any]) -> BillingSettings:
        data = await self._put("/settings", json=settings_data)
        return BillingSettings.model_validate(data)

    async def get_default_currency(self) -> str:
        data = await self._get("/settings/default-currency")
        return data.get("currency", "") if data else ""

    async def set_default_currency(self, currency: str) -> None:
        await self._put("/settings/default-currency", json={"currency": currency})

    # ------------------------------------------------------------------ #
    # Statistics
    # ------------------------------------------------------------------ #

    async def get_statistics(self) -> BillingStatistics:
        data = await self._get("/statistics")
        return BillingStatistics.model_validate(data)

    async def get_funnel_stats(self, date_from: datetime, date_to: datetime) -> BillingFunnelStats:
        """Fetch new-user/trial/purchase funnel counts for a UTC time range.

        Calls GET /api/v1/internal/stats/funnel?from=<RFC3339 UTC>&to=<RFC3339 UTC>.
        """
        data = await self._get(
            "/stats/funnel",
            params={
                "from": to_rfc3339_utc(date_from),
                "to": to_rfc3339_utc(date_to),
            },
        )
        return BillingFunnelStats.model_validate(data)

    # ------------------------------------------------------------------ #
    # Payment Gateways
    # ------------------------------------------------------------------ #

    async def list_gateways(self) -> list[BillingPaymentGateway]:
        data = await self._get("/gateways")
        return [BillingPaymentGateway.model_validate(g) for g in (data or [])]

    async def list_active_gateways(self) -> list[BillingPaymentGateway]:
        data = await self._get("/gateways/active")
        return [BillingPaymentGateway.model_validate(g) for g in (data or [])]

    async def get_gateway(self, gateway_id: int) -> Optional[BillingPaymentGateway]:
        try:
            data = await self._get(f"/gateways/{gateway_id}")
            return BillingPaymentGateway.model_validate(data) if data else None
        except BillingClientError as e:
            if e.status_code == 404:
                return None
            raise

    async def get_gateway_by_type(self, gateway_type: str) -> Optional[BillingPaymentGateway]:
        try:
            data = await self._get("/gateways/by-type", params={"type": gateway_type})
            return BillingPaymentGateway.model_validate(data) if data else None
        except BillingClientError as e:
            if e.status_code == 404:
                return None
            raise

    async def create_gateway(self, gateway_data: dict[str, Any]) -> BillingPaymentGateway:
        data = await self._post("/gateways", json=gateway_data)
        return BillingPaymentGateway.model_validate(data)

    async def update_gateway(self, gateway_data: dict[str, Any]) -> BillingPaymentGateway:
        data = await self._put("/gateways", json=gateway_data)
        return BillingPaymentGateway.model_validate(data)

    async def delete_gateway(self, gateway_id: int) -> bool:
        await self._delete("/gateways", json={"id": gateway_id})
        return True

    async def move_gateway_up(self, gateway_id: int) -> bool:
        await self._post(f"/gateways/{gateway_id}/move-up")
        return True

    async def create_test_payment(
        self, telegram_id: int, gateway_type: str
    ) -> BillingPaymentResult:
        data = await self._post(
            "/gateways/test-payment",
            json={
                "telegram_id": telegram_id,
                "gateway_type": gateway_type,
            },
        )
        return BillingPaymentResult.model_validate(data)

    # ------------------------------------------------------------------ #
    # Pricing
    # ------------------------------------------------------------------ #

    async def calculate_price(
        self,
        telegram_id: int,
        plan_id: int,
        duration_days: int,
        currency: str,
        experiment: Optional[dict[str, Any]] = None,
        channel_discount: Optional[dict[str, Any]] = None,
    ) -> BillingPriceDetails:
        payload: dict[str, Any] = {
            "telegram_id": telegram_id,
            "plan_id": plan_id,
            "duration_days": duration_days,
            "currency": currency,
        }
        if experiment is not None:
            payload["experiment"] = experiment
        if channel_discount is not None:
            payload["channel_discount"] = channel_discount

        data = await self._post("/pricing/calculate", json=payload)
        return BillingPriceDetails.model_validate(data)

    # ------------------------------------------------------------------ #
    # Referrals
    # ------------------------------------------------------------------ #

    async def link_referral(self, referrer_code: str, referred_telegram_id: int) -> None:
        await self._post(
            "/referral/link",
            json={
                "referrer_code": referrer_code,
                "referred_telegram_id": referred_telegram_id,
            },
        )

    async def get_referral_info(self, telegram_id: int) -> dict[str, Any]:
        data = await self._get(f"/referral/{telegram_id}")
        return data if data else {}

    async def create_referral(
        self,
        referrer_telegram_id: int,
        referred_telegram_id: int,
        level: int | str,
    ) -> BillingReferral:
        data = await self._post(
            "/referrals",
            json={
                "referrer_telegram_id": referrer_telegram_id,
                "referred_telegram_id": referred_telegram_id,
                "level": level,
            },
        )
        return BillingReferral.model_validate(data)

    async def get_referral_by_referred(self, telegram_id: int) -> Optional[BillingReferral]:
        data = await self._get(f"/referrals/by-referred/{telegram_id}")
        return BillingReferral.model_validate(data) if data else None

    async def get_referrals_by_referrer(self, telegram_id: int) -> list[BillingReferral]:
        data = await self._get(f"/referrals/by-referrer/{telegram_id}")
        return [BillingReferral.model_validate(r) for r in (data or [])]

    async def grant_subscription(
        self,
        telegram_id: int,
        plan_id: int,
        duration_days: int,
        reason: str,
    ) -> dict[str, Any]:
        data = await self._post(
            "/subscriptions/grant",
            json={
                "telegram_id": telegram_id,
                "plan_id": plan_id,
                "duration_days": duration_days,
                "reason": reason,
            },
        )
        return data if isinstance(data, dict) else {}

    async def create_referral_reward(
        self,
        referral_id: int,
        user_telegram_id: int,
        type: str,
        amount: int,
    ) -> BillingReferralReward:
        data = await self._post(
            "/referral/reward",
            json={
                "referral_id": referral_id,
                "user_telegram_id": user_telegram_id,
                "type": type,
                "amount": amount,
                "is_issued": False,
            },
        )
        return BillingReferralReward.model_validate(data)

    async def update_referral_reward(
        self, reward_id: int, is_issued: bool
    ) -> BillingReferralReward:
        data = await self._put(
            f"/referral/reward/{reward_id}",
            json={
                "is_issued": is_issued,
            },
        )
        return BillingReferralReward.model_validate(data)

    async def get_rewards_by_referral(self, referral_id: int) -> list[BillingReferralReward]:
        data = await self._get(f"/referral/rewards-by-referral/{referral_id}")
        return [BillingReferralReward.model_validate(r) for r in (data or [])]

    # ------------------------------------------------------------------ #
    # TG Proxies
    # ------------------------------------------------------------------ #

    async def get_tg_proxies(self, plan_id: int) -> list[BillingTGProxy]:
        data = await self._get("/tg-proxies", params={"plan_id": plan_id})
        return [BillingTGProxy.model_validate(p) for p in (data or [])]

    async def get_personal_tg_proxies(self, telegram_id: int) -> BillingPersonalProxies:
        data = await self._direct_request("GET", f"/tg-proxies/personal/{telegram_id}")
        return BillingPersonalProxies.model_validate(data or {})

    # ------------------------------------------------------------------ #
    # User reminders (durable claims and answers)
    # ------------------------------------------------------------------ #

    async def send_support_message(self, **message: Any) -> bool:
        """True when the customer already has an open ticket."""
        data = await self._direct_request("POST", "/support/messages", json=message)
        return bool(data["waiting"])

    async def report_support_delivery(self, message_id: int, delivery: str) -> None:
        await self._direct_request(
            "POST", f"/support/messages/{message_id}/delivery", json={"delivery": delivery}
        )

    async def active_customer_ids(self) -> list[int]:
        """Telegram ids of everyone with an active plan who has not blocked the bot."""
        data = await self._direct_request(
            "GET", "/broadcasts/audience", params={"audience": "SUBSCRIBED"}
        )
        return [int(user["TelegramID"]) for user in data or []]

    async def claim_user_reminder(self, telegram_id: int, kind: str, dedup_key: str) -> bool:
        """Record a reminder; False means the same (user, kind, key) already exists."""
        data = await self._direct_request(
            "POST",
            "/user-reminders/claim",
            json={"telegram_id": telegram_id, "kind": kind, "dedup_key": dedup_key},
        )
        return bool(data and data.get("claimed"))

    async def release_user_reminder(self, telegram_id: int, kind: str, dedup_key: str) -> bool:
        data = await self._direct_request(
            "POST",
            "/user-reminders/release",
            json={"telegram_id": telegram_id, "kind": kind, "dedup_key": dedup_key},
        )
        return bool(data and data.get("released"))

    async def answer_user_reminder(
        self,
        telegram_id: int,
        kind: str,
        dedup_key: str,
        answer: str,
        answer_text: str = "",
    ) -> bool:
        body: dict[str, Any] = {
            "telegram_id": telegram_id,
            "kind": kind,
            "dedup_key": dedup_key,
            "answer": answer,
        }
        if answer_text:
            body["answer_text"] = answer_text
        data = await self._direct_request("POST", "/user-reminders/answer", json=body)
        return bool(data and data.get("updated"))

    async def list_expiring_subscriptions(
        self, expires_after: datetime, expires_until: datetime
    ) -> list[BillingSubscription]:
        """Current ACTIVE subscriptions expiring in (expires_after, expires_until]."""
        data = await self._direct_request(
            "GET",
            "/subscriptions/expiring",
            params={
                "from": to_rfc3339_utc(expires_after),
                "to": to_rfc3339_utc(expires_until),
            },
        )
        return [BillingSubscription.model_validate(s) for s in (data or [])]

    async def list_user_reminders(
        self, telegram_id: int, kind: str = ""
    ) -> list[BillingUserReminder]:
        data = await self._direct_request(
            "GET", f"/user-reminders/{telegram_id}", params={"kind": kind}
        )
        return [BillingUserReminder.model_validate(r) for r in (data or [])]
