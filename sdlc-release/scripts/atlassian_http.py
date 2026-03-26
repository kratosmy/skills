#!/usr/bin/env python3
"""Shared helpers for the sdlc-release Atlassian Cloud scripts."""

from __future__ import annotations

import base64
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


DEFAULT_AUTH_ENV = {
    "bitbucket": {
        "bearer": "BITBUCKET_BEARER_TOKEN",
        "basic_user": "BITBUCKET_USERNAME",
        "basic_secret": "BITBUCKET_APP_PASSWORD",
    },
    "jira": {
        "bearer": "JIRA_BEARER_TOKEN",
        "basic_user": "JIRA_USER_EMAIL",
        "basic_secret": "JIRA_API_TOKEN",
    },
}


class AtlassianApiError(RuntimeError):
    """Raised when an API call fails."""

    def __init__(self, message: str, status: int | None = None, body: Any | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.body = body


def build_url(base_url: str, path: str, query: dict[str, Any] | None = None) -> str:
    url = base_url.rstrip("/") + "/" + path.lstrip("/")
    if query:
        filtered = {
            key: value
            for key, value in query.items()
            if value is not None and value != ""
        }
        if filtered:
            url += "?" + urllib.parse.urlencode(filtered, doseq=True)
    return url


def resolve_auth_headers(
    service: str,
    bearer_env: str | None = None,
    basic_user_env: str | None = None,
    basic_secret_env: str | None = None,
) -> dict[str, str]:
    defaults = DEFAULT_AUTH_ENV[service]
    bearer_name = bearer_env or defaults["bearer"]
    basic_user_name = basic_user_env or defaults["basic_user"]
    basic_secret_name = basic_secret_env or defaults["basic_secret"]

    bearer_token = os.getenv(bearer_name)
    if bearer_token:
        return {"Authorization": f"Bearer {bearer_token}"}

    basic_user = os.getenv(basic_user_name)
    basic_secret = os.getenv(basic_secret_name)
    if basic_user and basic_secret:
        token = base64.b64encode(f"{basic_user}:{basic_secret}".encode("utf-8")).decode("ascii")
        return {"Authorization": f"Basic {token}"}

    raise AtlassianApiError(
        (
            f"Missing authentication for {service}. "
            f"Set {bearer_name} or both {basic_user_name} and {basic_secret_name}."
        )
    )


def request_json(
    method: str,
    url: str,
    headers: dict[str, str],
    body: Any | None = None,
    dry_run: bool = False,
) -> Any:
    if dry_run:
        result = {"dry_run": True, "method": method, "url": url}
        if body is not None:
            result["body"] = body
        return result

    data = None
    request_headers = dict(headers)
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        request_headers["Content-Type"] = "application/json"

    request = urllib.request.Request(url, data=data, headers=request_headers, method=method)
    try:
        with urllib.request.urlopen(request) as response:
            raw = response.read().decode("utf-8")
            if not raw:
                return {}
            try:
                return json.loads(raw)
            except json.JSONDecodeError:
                return {"raw": raw}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        parsed = _safe_json(raw)
        message = f"{method} {url} failed with HTTP {exc.code}"
        raise AtlassianApiError(message, status=exc.code, body=parsed) from exc
    except urllib.error.URLError as exc:
        raise AtlassianApiError(f"{method} {url} failed: {exc.reason}") from exc


def paged_get(url: str, headers: dict[str, str], dry_run: bool = False) -> list[Any]:
    if dry_run:
        return [request_json("GET", url, headers, dry_run=True)]

    values: list[Any] = []
    next_url = url
    while next_url:
        payload = request_json("GET", next_url, headers)
        if isinstance(payload, dict) and "values" in payload:
            values.extend(payload.get("values", []))
            next_url = payload.get("next")
        else:
            raise AtlassianApiError(f"Expected a paginated response from {next_url}", body=payload)
    return values


def load_json_input(value: str) -> Any:
    if os.path.exists(value):
        with open(value, "r", encoding="utf-8") as handle:
            return json.load(handle)
    return json.loads(value)


def parse_key_value_pairs(items: list[str] | None) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for item in items or []:
        if "=" not in item:
            raise AtlassianApiError(f"Expected key=value input, received: {item}")
        key, raw_value = item.split("=", 1)
        result[key] = _safe_json(raw_value)
    return result


def emit_json(payload: Any) -> None:
    json.dump(payload, sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")


def _safe_json(value: str) -> Any:
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return value
