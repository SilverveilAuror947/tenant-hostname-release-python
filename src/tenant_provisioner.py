"""Tenant hostname provisioning for a developer-tools service."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: object, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class TenantRequest:
    tenant_id: str
    zone: str
    target: str
    storage_bucket: str


@dataclass(frozen=True)
class TenantResult:
    hostname: str
    zone_id: str
    asset_url: str
    release_state: str


class InfraiClient:
    def __init__(self, key: str, base_url: str = "https://api.infrai.cc"):
        self.key = key
        self.base_url = base_url.rstrip("/")

    def _request(self, method: str, path: str, *, body: dict | None = None,
                 query: dict | None = None) -> dict:
        if query:
            path = f"{path}?{urlencode(query)}"
        payload = None if body is None else json.dumps(body).encode()
        headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        for attempt in range(4):
            request = Request(self.base_url + path, data=payload, headers=headers, method=method)
            try:
                with urlopen(request, timeout=20) as response:
                    status = response.status
                    raw = response.read()
            except HTTPError as exc:
                status = exc.code
                raw = exc.read()
                if status == 429 and attempt < 3:
                    retry_after = exc.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after else 2**attempt
                    time.sleep(delay)
                    continue
                if status >= 500 and attempt < 3:
                    time.sleep(2**attempt)
                    continue
            except URLError as exc:
                if attempt == 3:
                    raise RuntimeError(f"transport error: {exc.reason}") from exc
                time.sleep(2**attempt)
                continue
            envelope = json.loads(raw.decode())
            if not envelope.get("ok"):
                error = envelope.get("error", {})
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
            return envelope
        raise RuntimeError("request retries exhausted")

    def add_zone(self, domain: str) -> dict:
        return self._request("POST", "/v1/dns/domain/add", body={"domain": domain})

    def upsert_record(self, zone_id: str, name: str, content: str, record_id: str) -> dict:
        return self._request("PUT", "/v1/dns/record/upsert", body={
            "zone_id": zone_id, "record_type": "CNAME", "name": name,
            "content": content, "record_id": record_id,
        })

    def presign_asset(self, bucket: str, key: str) -> dict:
        # Infrai capability: storage.object.presign
        return self._request(
            "POST", f"/v1/storage/object/presign/{bucket}/{key}",
            body={"op": "get", "expires_seconds": 900, "response_disposition": "inline"},
        )


def provision_tenant(client: InfraiClient, request: TenantRequest) -> TenantResult:
    """Create a tenant hostname, then return a signed asset URL on that hostname."""
    hostname = f"{request.tenant_id}.{request.zone}"
    zone = client.add_zone(hostname)
    zone_id = str(zone["data"]["zone_id"])
    client.upsert_record(zone_id, "@", request.target, f"tenant-{request.tenant_id}")
    asset = client.presign_asset(request.storage_bucket, f"tenants/{request.tenant_id}/release.json")
    asset_url = asset["data"]["url"]
    return TenantResult(hostname, zone_id, asset_url, "released")


def client_from_environment() -> InfraiClient:
    key = os.environ.get("INFRAI_API_KEY")
    if not key:
        raise RuntimeError("INFRAI_API_KEY is required")
    return InfraiClient(key)
