"""Tenant-aware smart-crop workflow for a media publishing service."""

from __future__ import annotations

import base64
import json
import os
import time
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote
from urllib.request import Request, urlopen

SMART_CROP_CAPABILITY = "image.smart_crop"


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.status = status


@dataclass(frozen=True)
class Tenant:
    tenant_id: str
    bucket: str
    active: bool = True


@dataclass(frozen=True)
class CropRequest:
    image: Any
    variants: tuple[str, ...]


class InfraiClient:
    def __init__(self, api_key: str, base_url: str = "https://api.infrai.cc") -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    def request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        for attempt in range(3):
            request = Request(self.base_url + path, data=payload, headers=headers, method=method)
            try:
                with urlopen(request, timeout=30) as response:
                    status = response.status
                    raw = response.read()
            except HTTPError as error:
                status = error.code
                raw = error.read()
                if status == 429 and attempt < 2:
                    retry_after = error.headers.get("Retry-After")
                    time.sleep(float(retry_after) if retry_after else 2**attempt)
                    continue
                if status >= 500:
                    raise InfraiError("HTTP_ERROR", {"status": status}, status) from error
            except URLError as error:
                raise InfraiError("TRANSPORT_ERROR", str(error.reason), 0) from error
            envelope = json.loads(raw.decode("utf-8"))
            if not envelope.get("ok"):
                error = envelope.get("error", {})
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
            return envelope.get("data", {})
        raise InfraiError("RATE_LIMITED", {}, 429)

    def create_bucket(self, name: str) -> dict[str, Any]:
        return self.request("POST", "/v1/storage/bucket/create", {"name": name})

    def smart_crop(self, image: str, aspect: str) -> dict[str, Any]:
        return self.request("POST", "/v1/image/smart_crop", {"image": image, "aspect": aspect})

    def put_variant(self, bucket: str, key: str, data_base64: str) -> dict[str, Any]:
        path = f"/v1/storage/object/put/{quote(bucket, safe='')}/{quote(key, safe='')}"
        return self.request("PUT", path, {"data_base64": data_base64})


class CropService:
    def __init__(self, client: InfraiClient) -> None:
        self.client = client

    def onboard(self, tenant: Tenant) -> None:
        self.client.create_bucket(tenant.bucket)

    def publish_variants(self, tenant: Tenant, request: CropRequest) -> list[str]:
        if not tenant.active:
            raise ValueError("tenant account is inactive")
        results: list[str] = []
        for aspect in request.variants:
            crop = self.client.smart_crop(request.image, aspect)
            data_url = crop.get("url")
            if not isinstance(data_url, str) or not data_url.startswith("data:"):
                raise ValueError("smart crop did not return image data")
            try:
                header, payload = data_url.split(",", 1)
                if ";base64" not in header:
                    raise ValueError
                encoded = base64.b64encode(base64.b64decode(unquote(payload), validate=True)).decode("ascii")
            except (ValueError, base64.binascii.Error) as error:
                raise ValueError("smart crop did not return image data") from error
            image_name = request.image.rsplit('/', 1)[-1] if isinstance(request.image, str) else "hero.jpg"
            key = f"{tenant.tenant_id}/{image_name}-{aspect.replace(':', 'x')}.jpg"
            self.client.put_variant(tenant.bucket, key, encoded)
            results.append(key)
        return results

    def deactivate(self, tenant: Tenant) -> Tenant:
        return Tenant(tenant.tenant_id, tenant.bucket, active=False)


def client_from_environment() -> InfraiClient:
    api_key = os.environ["INFRAI_API_KEY"]
    return InfraiClient(api_key)


def demo() -> None:
    service = CropService(client_from_environment())
    tenant = Tenant("creator-studio", "creator-studio-assets")
    service.onboard(tenant)
    image = {
        "base64": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    }
    keys = service.publish_variants(tenant, CropRequest(image, ("1:1", "16:9", "9:16")))
    print(json.dumps({"tenant": tenant.tenant_id, "stored_variants": keys}, indent=2))


if __name__ == "__main__":
    demo()
