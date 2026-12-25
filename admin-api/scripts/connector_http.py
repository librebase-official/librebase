"""HTTP helpers for OSS connector adapters (injectable for unit tests)."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any, Callable

from connectors import ConnectorError

HttpJsonFn = Callable[[str, str, dict[str, str], bytes | None], dict[str, Any]]

_http_json: HttpJsonFn | None = None


def set_http_json(fn: HttpJsonFn | None) -> None:
    global _http_json
    _http_json = fn


def default_http_json(
    method: str,
    url: str,
    headers: dict[str, str],
    body: bytes | None,
) -> dict[str, Any]:
    req = urllib.request.Request(url, data=body, headers=headers, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read()
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            status = resp.status
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        resp_headers = {k.lower(): v for k, v in exc.headers.items()}
        status = exc.code
    parsed: Any = None
    if raw:
        try:
            parsed = json.loads(raw.decode())
        except (UnicodeDecodeError, json.JSONDecodeError):
            parsed = raw.decode(errors="replace")
    return {"status": status, "headers": resp_headers, "body": parsed, "raw": raw}


def http_json(
    method: str,
    url: str,
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
    *,
    max_429_retries: int = 2,
) -> dict[str, Any]:
    """Perform JSON HTTP; honors Retry-After on 429 up to max_429_retries."""
    fn = _http_json or default_http_json
    hdrs = dict(headers or {})
    attempts = 0
    while True:
        result = fn(method, url, hdrs, body)
        status = int(result.get("status", 0))
        if status != 429 or attempts >= max_429_retries:
            return result
        retry_after = result.get("headers", {}).get("retry-after", "1")
        try:
            delay = float(retry_after)
        except (TypeError, ValueError):
            delay = 1.0
        time.sleep(min(delay, 30.0))
        attempts += 1


def upstream_base(config: dict[str, Any]) -> str:
    base = (
        config.get("mockBaseUrl")
        or config.get("upstreamBaseUrl")
        or config.get("apiBaseUrl")
        or ""
    )
    return str(base).rstrip("/")


def parse_json_response(
    result: dict[str, Any],
    *,
    retryable_codes: frozenset[int] = frozenset({429, 500, 502, 503, 504}),
) -> Any:
    status = int(result.get("status", 0))
    body = result.get("body")
    if status < 200 or status >= 300:
        hint = None
        if status == 429:
            hint = "Upstream rate-limited; retry after Retry-After."
        msg = "upstream request failed"
        if isinstance(body, dict) and body.get("error"):
            msg = str(body.get("error"))
        elif isinstance(body, str):
            msg = body
        raise ConnectorError(
            msg,
            code="upstream_http_error",
            hint=hint,
            retryable=status in retryable_codes,
            status=502 if status >= 500 else 400,
        )
    return body


def auth_headers_bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "Accept": "application/json"}


def auth_headers_basic(username: str, password: str) -> dict[str, str]:
    import base64

    raw = f"{username}:{password}".encode()
    return {
        "Authorization": "Basic " + base64.b64encode(raw).decode(),
        "Accept": "application/json",
    }