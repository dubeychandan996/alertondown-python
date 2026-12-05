"""AlertOnDown API client and dead-man's-switch heartbeat decorator (zero dependencies)."""

from __future__ import annotations

import functools
import inspect
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Dict, Optional, TypeVar

DEFAULT_BASE_URL = "https://alertondown.com"
SDK_VERSION = "1.0.0"

F = TypeVar("F", bound=Callable[..., Any])


class AlertOnDownError(RuntimeError):
    """Raised when the AlertOnDown API returns an error response."""

    def __init__(self, message: str, status: int = 0, body: Any = None) -> None:
        super().__init__(message)
        self.status = status
        self.body = body


def _default_transport(url: str, method: str, headers: Dict[str, str], body: Optional[bytes], timeout: float) -> tuple[int, str]:
    req = urllib.request.Request(url=url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", errors="replace") if err.fp else ""
        return err.code, raw


class Heartbeat:
    """Dead-man's-switch heartbeat helper supporting /start, success, /fail, context manager & decorator."""

    def __init__(
        self,
        token_or_url: str,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 10.0,
        swallow_errors: bool = True,
        transport: Optional[Callable[[str, str, Dict[str, str], Optional[bytes], float], tuple[int, str]]] = None,
    ) -> None:
        cleaned = token_or_url.strip().rstrip("/")
        if cleaned.startswith("http://") or cleaned.startswith("https://"):
            self.hb_url = cleaned
        else:
            self.hb_url = f"{base_url.rstrip('/')}/hb/{urllib.parse.quote(cleaned, safe='')}"
        self.timeout = timeout
        self.swallow_errors = swallow_errors
        self._transport = transport or _default_transport
        self._started_at: Optional[float] = None

    def _send(self, suffix: str, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        url = f"{self.hb_url}{suffix}"
        data = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "User-Agent": f"alertondown-python/{SDK_VERSION}",
        }
        try:
            status, text = self._transport(url, "POST", headers, data, self.timeout)
            parsed = json.loads(text) if text.strip() else {"ok": True}
            if status >= 400:
                raise AlertOnDownError(parsed.get("error") or f"Heartbeat HTTP {status}", status=status, body=parsed)
            return parsed
        except Exception:
            if not self.swallow_errors:
                raise
            return None

    def start(self) -> Optional[Dict[str, Any]]:
        self._started_at = time.monotonic()
        return self._send("/start", {"status": "start"})

    def ping(self, *, duration_ms: Optional[int] = None, message: Optional[str] = None) -> Optional[Dict[str, Any]]:
        payload: Dict[str, Any] = {"status": "ok", "exitCode": 0}
        if duration_ms is not None:
            payload["durationMs"] = max(1, int(duration_ms))
        if message:
            payload["message"] = message[:500]
        return self._send("", payload)

    def fail(
        self,
        *,
        exit_code: int = 1,
        duration_ms: Optional[int] = None,
        message: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        payload: Dict[str, Any] = {"status": "fail", "exitCode": int(exit_code)}
        if duration_ms is not None:
            payload["durationMs"] = max(1, int(duration_ms))
        if message:
            payload["message"] = message[:500]
        return self._send("/fail", payload)

    def __enter__(self) -> "Heartbeat":
        self.start()
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        elapsed = max(1, int((time.monotonic() - (self._started_at or time.monotonic())) * 1000))
        if exc is None:
            self.ping(duration_ms=elapsed)
        else:
            self.fail(exit_code=1, duration_ms=elapsed, message=f"{exc_type.__name__}: {exc}")
        return False


def heartbeat(
    token_or_url: str,
    *,
    base_url: str = DEFAULT_BASE_URL,
    timeout: float = 10.0,
    swallow_errors: bool = True,
    transport: Optional[Callable[[str, str, Dict[str, str], Optional[bytes], float], tuple[int, str]]] = None,
) -> Callable[[F], F]:
    """Decorator for sync or async Python cron jobs (Airflow, Celery, FastAPI, scripts)."""

    def decorator(fn: F) -> F:
        if inspect.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                hb = Heartbeat(
                    token_or_url,
                    base_url=base_url,
                    timeout=timeout,
                    swallow_errors=swallow_errors,
                    transport=transport,
                )
                hb.start()
                t0 = time.monotonic()
                try:
                    result = await fn(*args, **kwargs)
                except Exception as exc:
                    elapsed = max(1, int((time.monotonic() - t0) * 1000))
                    hb.fail(exit_code=1, duration_ms=elapsed, message=f"{type(exc).__name__}: {exc}")
                    raise
                elapsed = max(1, int((time.monotonic() - t0) * 1000))
                hb.ping(duration_ms=elapsed)
                return result

            return async_wrapper  # type: ignore[return-value]

        @functools.wraps(fn)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            with Heartbeat(
                token_or_url,
                base_url=base_url,
                timeout=timeout,
                swallow_errors=swallow_errors,
                transport=transport,
            ):
                return fn(*args, **kwargs)

        return sync_wrapper  # type: ignore[return-value]

    return decorator


class AlertOnDown:
    """Zero-dependency REST v1 & free diagnostics client for AlertOnDown.com."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 15.0,
        transport: Optional[Callable[[str, str, Dict[str, str], Optional[bytes], float], tuple[int, str]]] = None,
    ) -> None:
        self.api_key = (api_key if api_key is not None else os.environ.get("ALERTONDOWN_API_KEY", "")).strip()
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._transport = transport or _default_transport

    def request(
        self,
        path: str,
        *,
        method: str = "GET",
        body: Optional[Dict[str, Any]] = None,
        auth: bool = True,
    ) -> Dict[str, Any]:
        headers = {
            "Content-Type": "application/json",
            "User-Agent": f"alertondown-python/{SDK_VERSION}",
        }
        if auth:
            if not self.api_key:
                raise AlertOnDownError(
                    "Missing AlertOnDown API key. Pass api_key=... or set ALERTONDOWN_API_KEY.",
                    status=401,
                )
            headers["Authorization"] = f"Bearer {self.api_key}"

        raw_body = json.dumps(body).encode("utf-8") if body is not None else None
        status, text = self._transport(f"{self.base_url}{path}", method, headers, raw_body, self.timeout)
        try:
            parsed: Dict[str, Any] = json.loads(text) if text.strip() else {}
        except json.JSONDecodeError:
            parsed = {"raw": text}

        if status >= 400:
            raise AlertOnDownError(parsed.get("error") or f"HTTP {status} on {method} {path}", status=status, body=parsed)
        return parsed

    # Monitors
    def list_monitors(self) -> Dict[str, Any]:
        return self.request("/api/v1/monitors")

    def create_monitor(
        self,
        friendly_name: str,
        target_url: str,
        *,
        monitor_type: str = "http",
        interval_sec: int = 60,
        **extra: Any,
    ) -> Dict[str, Any]:
        payload = {
            "friendlyName": friendly_name,
            "targetUrl": target_url,
            "monitorType": monitor_type,
            "intervalSec": interval_sec,
            **extra,
        }
        return self.request("/api/v1/monitors", method="POST", body=payload)

    def pause_monitor(self, monitor_id: int | str) -> Dict[str, Any]:
        return self.request(f"/api/v1/monitors/{monitor_id}", method="PATCH", body={"status": "paused"})

    def resume_monitor(self, monitor_id: int | str) -> Dict[str, Any]:
        return self.request(f"/api/v1/monitors/{monitor_id}", method="PATCH", body={"status": "up"})

    def probe_monitor(self, monitor_id: int | str) -> Dict[str, Any]:
        return self.request(f"/api/v1/monitors/{monitor_id}/probe", method="POST")

    def delete_monitor(self, monitor_id: int | str) -> Dict[str, Any]:
        return self.request(f"/api/v1/monitors/{monitor_id}", method="DELETE")

    # Incidents & Deploys
    def list_incidents(self, *, status: Optional[str] = None, limit: Optional[int] = None) -> Dict[str, Any]:
        params = {}
        if status:
            params["status"] = status
        if limit:
            params["limit"] = str(limit)
        qs = f"?{urllib.parse.urlencode(params)}" if params else ""
        return self.request(f"/api/v1/incidents{qs}")

    def acknowledge_incident(self, incident_id: int | str) -> Dict[str, Any]:
        return self.request(f"/api/v1/incidents/{incident_id}/acknowledge", method="POST")

    def resolve_incident(self, incident_id: int | str) -> Dict[str, Any]:
        return self.request(f"/api/v1/incidents/{incident_id}/resolve", method="POST")

    def record_deploy(
        self,
        title: str,
        *,
        version: Optional[str] = None,
        environment: str = "production",
        commit_sha: Optional[str] = None,
        author: Optional[str] = None,
        monitor_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"title": title, "environment": environment}
        if version:
            payload["version"] = version
        if commit_sha:
            payload["commitSha"] = commit_sha
        if author:
            payload["author"] = author
        if monitor_id is not None:
            payload["monitorId"] = monitor_id
        return self.request("/api/v1/deploys", method="POST", body=payload)

    # Zero-signup Free Edge Diagnostics
    def check_http(self, target: str) -> Dict[str, Any]:
        return self.request("/api/v1/tools/check", method="POST", auth=False, body={"mode": "http", "target": target})

    def check_ssl(self, target: str) -> Dict[str, Any]:
        return self.request("/api/v1/tools/check", method="POST", auth=False, body={"mode": "ssl", "target": target})

    def check_dns(self, target: str) -> Dict[str, Any]:
        return self.request("/api/v1/tools/check", method="POST", auth=False, body={"mode": "dns", "target": target})

    def check_rbl(self, target: str) -> Dict[str, Any]:
        return self.request("/api/v1/tools/check", method="POST", auth=False, body={"mode": "blacklist", "target": target})

    def check_headers(self, target: str) -> Dict[str, Any]:
        return self.request("/api/v1/tools/check", method="POST", auth=False, body={"mode": "headers", "target": target})

    def heartbeat(self, token_or_url: str, **kwargs: Any) -> Heartbeat:
        return Heartbeat(token_or_url, base_url=self.base_url, transport=self._transport, **kwargs)
