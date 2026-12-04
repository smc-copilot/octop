#!/usr/bin/env python3
"""Publish instance-private enterprise-ui/config.json from a ui.env file.

Reads only the named instance env (not OCTOP_HOME/env). Writes
``{"weknoraEmbedUrl": <url or null>}`` atomically into the instance
Dashboard directory. Invalid addresses are published as closed and reported
to the operator.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import urllib.error
import urllib.request
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

VARIABLE = "OCTOP_WEKNORA_EMBED_URL"
CONFIG_RELATIVE = Path("enterprise-ui") / "config.json"
REFUSED_ENV_NAME = "env"
# World-readable so the Octop service user can serve the overlay JSON.
# mkstemp defaults to 0600, which would 403 the browser fetch.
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


def parse_ui_env(text: str) -> str | None:
    """Return the last OCTOP_WEKNORA_EMBED_URL assignment, or None if omitted."""
    found: str | None = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        if key.strip() != VARIABLE:
            continue
        found = _unquote(value.strip())
    return found


def classify_embed_url(raw: str | None) -> tuple[str | None, str | None]:
    """Return ``(url_or_none, error_category_or_none)``.

    Missing / blank is a clean disable (no error). Invalid values disable
    the entry and set an error category for the operator report.
    """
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


def write_config_atomic(path: Path, embed_url: str | None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps({"weknoraEmbedUrl": embed_url}, ensure_ascii=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(
        prefix=".config.json.",
        suffix=".tmp",
        dir=str(path.parent),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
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
    expected: str | None,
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
    if not isinstance(data, dict) or "weknoraEmbedUrl" not in data:
        return {"status": "mismatch"}
    observed = data.get("weknoraEmbedUrl")
    if observed == expected:
        return {"status": "matched"}
    return {"status": "mismatch", "observed": observed}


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

    raw: str | None = None
    if env_path is not None and env_path.is_file():
        raw = parse_ui_env(env_path.read_text(encoding="utf-8"))
    embed_url, config_error = classify_embed_url(raw)

    result: dict[str, Any] = {
        "ok": False,
        "instance": instance,
        "action": "enable" if embed_url else "disable",
        "weknoraEmbedUrl": embed_url,
        "config_error": None,
        "write": {"path": str(dashboard_dir / CONFIG_RELATIVE), "status": "pending"},
        "verify": {"status": "unknown"},
    }
    if config_error:
        result["config_error"] = {
            "instance": instance,
            "variable": VARIABLE,
            "category": config_error,
        }

    dest = dashboard_dir / CONFIG_RELATIVE
    try:
        write_config_atomic(dest, embed_url)
    except OSError as exc:
        result["write"] = {"path": str(dest), "status": "failed", "error": type(exc).__name__}
        return result

    result["write"] = {"path": str(dest), "status": "written"}
    if verify_url:
        result["verify"] = verify_published(
            verify_url,
            embed_url,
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
    if result.get("config_error"):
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
