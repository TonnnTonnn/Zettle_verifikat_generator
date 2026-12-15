from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Iterable
import time

import requests

from .utils import iso_z


class ZettleApiError(RuntimeError):
    pass


class ZettleClient:
    OAUTH_BASE = "https://oauth.zettle.com"
    FINANCE_BASE = "https://finance.izettle.com/v2"
    PURCHASE_BASE = "https://purchase.izettle.com"
    PRODUCT_BASE = "https://products.izettle.com"

    def __init__(self, client_id: str, api_key: str, timeout: int = 45):
        if not client_id.strip() or not api_key.strip():
            raise ValueError("Client ID and API key are required.")
        self.client_id = client_id.strip()
        self.api_key = api_key.strip()
        self.timeout = timeout
        self.session = requests.Session()
        self.access_token: str | None = None

    def authenticate(self) -> None:
        response = self.session.post(
            f"{self.OAUTH_BASE}/token",
            data={
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "client_id": self.client_id,
                "assertion": self.api_key,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=self.timeout,
        )
        self._raise(response, "OAuth token exchange failed")
        payload = response.json()
        token = payload.get("access_token")
        if not token:
            raise ZettleApiError("OAuth response did not contain access_token.")
        self.access_token = token
        self.session.headers.update({"Authorization": f"Bearer {token}"})

    def _ensure_auth(self) -> None:
        if not self.access_token:
            self.authenticate()

    @staticmethod
    def _raise(response: requests.Response, context: str) -> None:
        if response.ok:
            return
        try:
            body = response.json()
        except Exception:
            body = response.text[:1000]
        raise ZettleApiError(f"{context}: HTTP {response.status_code}: {body}")

    def _get(self, url: str, *, params: Any = None, context: str = "Zettle API request") -> Any:
        self._ensure_auth()
        response = self.session.get(url, params=params, timeout=self.timeout)
        if response.status_code == 401:
            self.authenticate()
            response = self.session.get(url, params=params, timeout=self.timeout)
        self._raise(response, context)
        return response.json()

    def user_info(self) -> dict[str, Any]:
        data = self._get(f"{self.OAUTH_BASE}/users/self", context="Fetching Zettle user info failed")
        if not isinstance(data, dict):
            raise ZettleApiError("Unexpected user info response.")
        return data

    def finance_transactions(
        self,
        start: datetime,
        end: datetime,
        *,
        transaction_types: Iterable[str] | None = None,
        account: str = "LIQUID",
    ) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        limit = 10000
        offset = 0
        while True:
            params: list[tuple[str, str | int]] = [
                ("start", iso_z(start)),
                ("end", iso_z(end)),
                ("limit", limit),
                ("offset", offset),
            ]
            if transaction_types:
                for transaction_type in transaction_types:
                    params.append(("includeTransactionType", transaction_type))
            data = self._get(
                f"{self.FINANCE_BASE}/accounts/{account}/transactions",
                params=params,
                context="Fetching Finance API transactions failed",
            )
            if isinstance(data, list):
                rows = data
            elif isinstance(data, dict):
                rows = data.get("data", [])
            else:
                raise ZettleApiError("Unexpected Finance API transaction response.")

            if not isinstance(rows, list):
                raise ZettleApiError("Unexpected Finance API transaction response.")
            result.extend(rows)
            if len(rows) < limit:
                break
            offset += limit
        return result

    def account_balance(self, at: datetime, *, account: str = "LIQUID") -> dict[str, Any]:
        data = self._get(
            f"{self.FINANCE_BASE}/accounts/{account}/balance",
            params={"at": iso_z(at)},
            context="Fetching Finance API balance failed",
        )
        return data.get("data", data) if isinstance(data, dict) else {}

    @staticmethod
    def _purchase_retention_start(now: datetime | None = None) -> datetime:
        """Earliest UTC date accepted by Zettle's rolling three-year Purchase API window."""
        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None:
            current = current.replace(tzinfo=timezone.utc)
        current = current.astimezone(timezone.utc)
        try:
            cutoff_date = current.date().replace(year=current.year - 3)
        except ValueError:
            # 29 February -> 28 February in a non-leap cutoff year.
            cutoff_date = current.date().replace(year=current.year - 3, day=28)
        return datetime.combine(cutoff_date, datetime.min.time(), tzinfo=timezone.utc)

    def purchases(self, start: datetime, end: datetime) -> list[dict[str, Any]]:
        retention_start = self._purchase_retention_start()
        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
        else:
            start = start.astimezone(timezone.utc)
        if end.tzinfo is None:
            end = end.replace(tzinfo=timezone.utc)
        else:
            end = end.astimezone(timezone.utc)
        start = max(start, retention_start)
        if end <= start:
            raise ZettleApiError(
                "The requested purchase period is outside Zettle's available three-year Purchase API history."
            )

        result: list[dict[str, Any]] = []
        last_hash: str | None = None
        seen_hashes: set[str] = set()
        while True:
            params: dict[str, Any] = {
                "startDate": iso_z(start),
                "endDate": iso_z(end),
                "limit": 1000,
                "descending": "false",
            }
            if last_hash:
                params["lastPurchaseHash"] = last_hash
            data = self._get(
                f"{self.PURCHASE_BASE}/purchases/v2",
                params=params,
                context="Fetching Purchase API purchases failed",
            )
            rows = data.get("purchases", []) if isinstance(data, dict) else []
            if not isinstance(rows, list):
                raise ZettleApiError("Unexpected Purchase API response.")
            result.extend(rows)
            next_hash = data.get("lastPurchaseHash") if isinstance(data, dict) else None
            if len(rows) < 1000 or not next_hash:
                break
            if next_hash in seen_hashes:
                raise ZettleApiError("Purchase API pagination repeated the same lastPurchaseHash.")
            seen_hashes.add(next_hash)
            last_hash = next_hash
            time.sleep(0.05)
        return result

    def categories(self) -> list[dict[str, Any]]:
        data = self._get(
            f"{self.PRODUCT_BASE}/organizations/self/categories/v2",
            context="Fetching Product Library categories failed",
        )
        if isinstance(data, dict) and isinstance(data.get("categories"), list):
            return data["categories"]
        raise ZettleApiError("Unexpected Product Library categories response.")

    def products(self) -> list[dict[str, Any]]:
        data = self._get(
            f"{self.PRODUCT_BASE}/organizations/self/products/v2",
            context="Fetching Product Library failed",
        )
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and isinstance(data.get("products"), list):
            return data["products"]
        raise ZettleApiError("Unexpected Product Library response.")
