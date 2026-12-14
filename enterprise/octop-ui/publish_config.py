#!/usr/bin/env python3
"""Publish instance-private enterprise-ui/config.json from ui.env + config.example.json.

Reads only the named instance env (not OCTOP_HOME/env). Loads the schema from
``config.example.json``, fills fields from ui.env, and atomically writes
``config.json`` into the instance Dashboard directory.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

REFUSED_ENV_NAME = "env"
CONFIG_DIR = Path("enterprise-ui")
EXAMPLE_NAME = "config.example.json"
CONFIG_NAME = "config.json"
CONFIG_RELATIVE = CONFIG_DIR / CONFIG_NAME
EXAMPLE_RELATIVE = CONFIG_DIR / EXAMPLE_NAME
REPO_ROOT = Path(__file__).resolve().parents[2]
BUNDLED_EXAMPLE = REPO_ROOT / "dashboard" / "public" / EXAMPLE_RELATIVE

# JSON field -> ui.env variable (extend when adding menus in config.example.json).
FIELD_ENV_MAP: dict[str, str] = {
    "weknoraEmbedUrl": "OCTOP_WEKNORA_EMBED_URL",
}

VARIABLE = FIELD_ENV_MAP["weknoraEmbedUrl"]

# World-readable so the Octop service user can serve the overlay JSON.
CONFIG_FILE_MODE = 0o644

UrlOpen = Callable[..., Any]


class PublishError(RuntimeError):
    """Write or verification failure that should be reported to ops."""


def _unquote(value: str) -> str:
    value = value.strip()
    if not value:
        return value
    if value[0] in {"'", '"'}:
        quote = value[0]
        end = value.find(quote, 1)
        if end != -1:
            return value[1:end]
        return value[1:]
    hash_at = value.find(" #")
    if hash_at != -1:
        return value[:hash_at].rstrip()
    return value


def parse_ui_env_variables(text: str) -> dict[str, str]:
    """Return the last assignment for each key in the ui.env file."""
    found: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if not key:
            continue
        found[key] = _unquote(value.strip())
    return found


def parse_ui_env(text: str) -> str | None:
    """Return the last OCTOP_WEKNORA_EMBED_URL assignment, or None if omitted."""
    variables = parse_ui_env_variables(text)
    raw = variables.get(VARIABLE)
    if raw is None:
        return None
    return raw.strip() or None


def classify_embed_url(raw: str | None) -> tuple[str | None, str | None]:
    """Return ``(url_or_none, error_category_or_none)``."""
    if raw is None:
        return None, None
    trimmed = raw.strip()
    if not trimmed:
        return None, None
    if any(ch.isspace() for ch in trimmed):
        return None, "invalid_url"
    try:
        parts = urlsplit(trimmed)
    except ValueError:
        return None, "invalid_url"
    if parts.scheme == "":
        return None, "relative_path"
    if parts.scheme not in {"http", "https"}:
        return None, "unsupported_protocol"
    if parts.username is not None or parts.password is not None:
        return None, "embedded_credentials"
    if not parts.hostname:
        return None, "invalid_url"
    try:
        _ = parts.port
    except ValueError:
        return None, "illegal_port"
    return trimmed, None


def load_example_schema(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        msg = f"config.example.json is missing or invalid: {path}"
        raise PublishError(msg) from exc
    if not isinstance(data, dict):
        raise PublishError(f"config.example.json must be a JSON object: {path}")
    return data


def resolve_example_path(dashboard_dir: Path) -> Path:
    in_dashboard = dashboard_dir / EXAMPLE_RELATIVE
    if in_dashboard.is_file():
        return in_dashboard
    if BUNDLED_EXAMPLE.is_file():
        return BUNDLED_EXAMPLE
    raise PublishError(
        f"config.example.json not found under {dashboard_dir / CONFIG_DIR} "
        f"and bundled template missing at {BUNDLED_EXAMPLE}"
    )


def ensure_example_in_dashboard(dashboard_dir: Path, example_path: Path) -> Path:
    """Copy schema into the dashboard tree when absent (e.g. first publish)."""
    dest = dashboard_dir / EXAMPLE_RELATIVE
    if dest.is_file():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(example_path.read_text(encoding="utf-8"), encoding="utf-8")
    return dest


def build_payload_from_template(
    template: Mapping[str, Any],
    env_variables: Mapping[str, str],
    *,
    instance: str,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    payload: dict[str, Any] = {}
    errors: list[dict[str, Any]] = []
    for field, default in template.items():
        env_name = FIELD_ENV_MAP.get(field)
        if env_name is None:
            payload[field] = default
            continue
        raw = env_variables.get(env_name)
        if raw is None or not str(raw).strip():
            payload[field] = None
            continue
        url, category = classify_embed_url(raw)
        payload[field] = url
        if category:
            errors.append(
                {
                    "instance": instance,
                    "variable": env_name,
                    "field": field,
                    "category": category,
                }
            )
    return payload, errors


def write_config_atomic(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(dict(payload), ensure_ascii=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(
        prefix=".config.json.",
        suffix=".tmp",
        dir=str(path.parent),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(body)
            handle.flush()
            os.fsync(handle.fileno())
        if os.name == "posix":
            os.chmod(tmp_name, CONFIG_FILE_MODE)
        os.replace(tmp_name, path)
    except Exception:
        with suppress(OSError):
            os.unlink(tmp_name)
        raise


def verify_published(
    verify_url: str,
    expected: Mapping[str, Any],
    *,
    timeout: float,
    urlopen: UrlOpen,
) -> dict[str, Any]:
    request = urllib.request.Request(
        verify_url,
        headers={"Accept": "application/json", "Cache-Control": "no-store"},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
            status = getattr(response, "status", None)
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return {"status": "failed"}
    if status not in (None, 200):
        return {"status": "failed"}
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        return {"status": "failed"}
    if not isinstance(data, dict):
        return {"status": "mismatch"}
    if data == dict(expected):
        return {"status": "matched"}
    return {"status": "mismatch", "observed": data}


def publish(
    *,
    instance: str,
    env_path: Path | None,
    dashboard_dir: Path,
    verify_url: str | None = None,
    timeout: float = 5.0,
    urlopen: UrlOpen = urllib.request.urlopen,
) -> dict[str, Any]:
    if env_path is not None and env_path.name == REFUSED_ENV_NAME:
        raise PublishError(
            "refusing to read a file named env (Octop manages OCTOP_HOME/env); "
            "pass the instance ui.env instead"
        )

    bundled = resolve_example_path(dashboard_dir)
    example_in_tree = ensure_example_in_dashboard(dashboard_dir, bundled)
    template = load_example_schema(example_in_tree)

    env_variables: dict[str, str] = {}
    if env_path is not None and env_path.is_file():
        env_variables = parse_ui_env_variables(env_path.read_text(encoding="utf-8"))

    payload, field_errors = build_payload_from_template(
        template, env_variables, instance=instance
    )
    embed_url = payload.get("weknoraEmbedUrl")

    result: dict[str, Any] = {
        "ok": False,
        "instance": instance,
        "action": "enable" if embed_url else "disable",
        "weknoraEmbedUrl": embed_url,
        "payload": payload,
        "config_error": field_errors[0] if len(field_errors) == 1 else None,
        "config_errors": field_errors,
        "write": {"path": str(dashboard_dir / CONFIG_RELATIVE), "status": "pending"},
        "verify": {"status": "unknown"},
    }

    dest = dashboard_dir / CONFIG_RELATIVE
    try:
        write_config_atomic(dest, payload)
    except OSError as exc:
        result["write"] = {"path": str(dest), "status": "failed", "error": type(exc).__name__}
        return result

    result["write"] = {"path": str(dest), "status": "written"}
    if verify_url:
        result["verify"] = verify_published(
            verify_url,
            payload,
            timeout=timeout,
            urlopen=urlopen,
        )
    else:
        result["verify"] = {"status": "unknown"}

    result["ok"] = result["write"]["status"] == "written" and result["verify"]["status"] in {
        "matched",
        "unknown",
    }
    return result


def _exit_code(result: dict[str, Any]) -> int:
    if result["write"]["status"] != "written":
        return 1
    if result["verify"]["status"] in {"mismatch", "failed"}:
        return 1
    if result.get("config_errors"):
        return 2
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--instance", required=True, help="ops registry id for this center")
    parser.add_argument(
        "--env",
        type=Path,
        help="instance ui.env path (example: /etc/smc/octop-ui/<instance>/ui.env)",
    )
    parser.add_argument(
        "--dashboard-dir",
        type=Path,
        required=True,
        help="instance Dashboard static root that contains enterprise-ui/",
    )
    parser.add_argument(
        "--verify-url",
        help="employee-origin URL of enterprise-ui/config.json; omit to leave verify unknown",
    )
    parser.add_argument("--timeout", type=float, default=5.0, help="verify request timeout seconds")
    args = parser.parse_args(argv)

    try:
        result = publish(
            instance=args.instance,
            env_path=args.env,
            dashboard_dir=args.dashboard_dir,
            verify_url=args.verify_url,
            timeout=args.timeout,
        )
    except PublishError as exc:
        sys.stderr.write(f"{exc}\n")
        return 1

    sys.stdout.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return _exit_code(result)


if __name__ == "__main__":
    raise SystemExit(main())