from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
MODULE_PATH = ROOT / "enterprise" / "octop-ui" / "publish_config.py"


def _load():
    spec = importlib.util.spec_from_file_location("publish_config", MODULE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


mod = _load()


def test_parse_ui_env_last_assignment_wins() -> None:
    text = """
# comment
export OCTOP_WEKNORA_EMBED_URL=http://old.example/kb
OCTOP_WEKNORA_EMBED_URL="http://kb.superic.com:8088/platform/knowledge-bases"
OTHER=1
"""
    assert mod.parse_ui_env(text) == "http://kb.superic.com:8088/platform/knowledge-bases"


@pytest.mark.parametrize(
    ("raw", "url", "error"),
    [
        (None, None, None),
        ("", None, None),
        ("   ", None, None),
        (
            " http://kb.superic.com:8088/platform/knowledge-bases ",
            "http://kb.superic.com:8088/platform/knowledge-bases",
            None,
        ),
        ("/platform/knowledge-bases", None, "relative_path"),
        ("kb.example.com/kb", None, "relative_path"),
        ("ftp://kb.example.com/kb", None, "unsupported_protocol"),
        ("http://user:pass@kb.example.com/kb", None, "embedded_credentials"),
        ("http://kb.example.com:999999/kb", None, "illegal_port"),
    ],
)
def test_classify_embed_url(raw: str | None, url: str | None, error: str | None) -> None:
    assert mod.classify_embed_url(raw) == (url, error)


def test_publish_writes_url_atomically(tmp_path: Path) -> None:
    env_path = tmp_path / "ui.env"
    env_path.write_text(
        "OCTOP_WEKNORA_EMBED_URL=https://kb.example.com/platform/knowledge-bases\n",
        encoding="utf-8",
    )
    dashboard = tmp_path / "dashboard"
    result = mod.publish(
        instance="sales",
        env_path=env_path,
        dashboard_dir=dashboard,
    )
    dest = dashboard / "enterprise-ui" / "config.json"
    assert result["ok"] is True
    assert result["action"] == "enable"
    assert json.loads(dest.read_text(encoding="utf-8")) == {
        "weknoraEmbedUrl": "https://kb.example.com/platform/knowledge-bases",
    }
    leftover = list((dashboard / "enterprise-ui").glob(".config.json.*"))
    assert leftover == []


def test_parse_ui_env_strips_unquoted_inline_comments() -> None:
    text = "OCTOP_WEKNORA_EMBED_URL=http://kb.example.com/kb # comment\nOTHER=1\n"
    assert mod.parse_ui_env(text) == "http://kb.example.com/kb"


def test_parse_ui_env_keeps_quoted_value_and_drops_trailing_comment() -> None:
    text = 'OCTOP_WEKNORA_EMBED_URL="https://kb.example.com/kb" # later\n'
    assert mod.parse_ui_env(text) == "https://kb.example.com/kb"


def test_publish_strips_inline_comment_and_enables(tmp_path: Path) -> None:
    env_path = tmp_path / "ui.env"
    env_path.write_text(
        "OCTOP_WEKNORA_EMBED_URL=https://kb.example.com/kb # ops note\n",
        encoding="utf-8",
    )
    dashboard = tmp_path / "dashboard"
    result = mod.publish(instance="sales", env_path=env_path, dashboard_dir=dashboard)
    assert result["config_error"] is None
    assert result["weknoraEmbedUrl"] == "https://kb.example.com/kb"
    payload = json.loads((dashboard / "enterprise-ui" / "config.json").read_text(encoding="utf-8"))
    assert payload == {"weknoraEmbedUrl": "https://kb.example.com/kb"}


@pytest.mark.parametrize(
    "raw",
    [
        "http://kb.example.com/kb # leftover",
        "http://kb.example.com/path with spaces",
        "http://kb.example.com/kb\tfoo",
    ],
)
def test_classify_embed_url_rejects_remaining_whitespace(raw: str) -> None:
    assert mod.classify_embed_url(raw) == (None, "invalid_url")


posix_only = pytest.mark.skipif(os.name != "posix", reason="chmod bits are POSIX")


@posix_only
def test_published_config_is_world_readable(tmp_path: Path) -> None:
    env_path = tmp_path / "ui.env"
    env_path.write_text(
        "OCTOP_WEKNORA_EMBED_URL=https://kb.example.com/kb\n",
        encoding="utf-8",
    )
    dashboard = tmp_path / "dashboard"
    mod.publish(instance="sales", env_path=env_path, dashboard_dir=dashboard)
    dest = dashboard / "enterprise-ui" / "config.json"
    assert dest.stat().st_mode & 0o777 == 0o644


def test_missing_or_empty_env_publishes_null(tmp_path: Path) -> None:
    dashboard = tmp_path / "dashboard"
    result = mod.publish(
        instance="sales",
        env_path=tmp_path / "missing.env",
        dashboard_dir=dashboard,
    )
    assert result["weknoraEmbedUrl"] is None
    assert result["config_error"] is None
    payload = json.loads((dashboard / "enterprise-ui" / "config.json").read_text(encoding="utf-8"))
    assert payload == {"weknoraEmbedUrl": None}

    env_path = tmp_path / "ui.env"
    env_path.write_text("OCTOP_WEKNORA_EMBED_URL=\n", encoding="utf-8")
    result = mod.publish(instance="sales", env_path=env_path, dashboard_dir=dashboard)
    assert result["weknoraEmbedUrl"] is None


def test_invalid_url_is_published_closed_and_reported(tmp_path: Path) -> None:
    env_path = tmp_path / "ui.env"
    env_path.write_text("OCTOP_WEKNORA_EMBED_URL=/relative\n", encoding="utf-8")
    dashboard = tmp_path / "dashboard"
    result = mod.publish(instance="sales", env_path=env_path, dashboard_dir=dashboard)
    assert result["ok"] is True
    assert result["config_error"] == {
        "instance": "sales",
        "variable": "OCTOP_WEKNORA_EMBED_URL",
        "field": "weknoraEmbedUrl",
        "category": "relative_path",
    }
    payload = json.loads((dashboard / "enterprise-ui" / "config.json").read_text(encoding="utf-8"))
    assert payload == {"weknoraEmbedUrl": None}
    assert mod._exit_code(result) == 2


def test_refuses_octop_home_env_filename(tmp_path: Path) -> None:
    env_path = tmp_path / "env"
    env_path.write_text("OCTOP_WEKNORA_EMBED_URL=https://kb.example.com/kb\n", encoding="utf-8")
    with pytest.raises(mod.PublishError, match="ui.env"):
        mod.publish(instance="sales", env_path=env_path, dashboard_dir=tmp_path / "dashboard")


class _FakeResponse:
    def __init__(self, body: bytes, status: int = 200) -> None:
        self._body = body
        self.status = status

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *args: object) -> None:
        return None


def test_verify_matched_and_unknown(tmp_path: Path) -> None:
    env_path = tmp_path / "ui.env"
    env_path.write_text(
        "OCTOP_WEKNORA_EMBED_URL=https://kb.example.com/kb\n",
        encoding="utf-8",
    )
    dashboard = tmp_path / "dashboard"

    def urlopen(request: Any, timeout: float = 0) -> _FakeResponse:
        assert request.full_url == "https://octop.example.com/enterprise-ui/config.json"
        return _FakeResponse(
            b'{"weknoraEmbedUrl":"https://kb.example.com/kb"}'
        )

    matched = mod.publish(
        instance="sales",
        env_path=env_path,
        dashboard_dir=dashboard,
        verify_url="https://octop.example.com/enterprise-ui/config.json",
        urlopen=urlopen,
    )
    assert matched["verify"]["status"] == "matched"
    assert matched["ok"] is True

    unknown = mod.publish(
        instance="sales",
        env_path=env_path,
        dashboard_dir=dashboard,
    )
    assert unknown["verify"]["status"] == "unknown"


def test_verify_mismatch_is_not_reported_as_success(tmp_path: Path) -> None:
    env_path = tmp_path / "ui.env"
    env_path.write_text("OCTOP_WEKNORA_EMBED_URL=\n", encoding="utf-8")
    dashboard = tmp_path / "dashboard"

    def urlopen(request: Any, timeout: float = 0) -> _FakeResponse:
        return _FakeResponse(b'{"weknoraEmbedUrl":"https://old.example/kb"}')

    result = mod.publish(
        instance="sales",
        env_path=env_path,
        dashboard_dir=dashboard,
        verify_url="https://octop.example.com/enterprise-ui/config.json",
        urlopen=urlopen,
    )
    assert result["write"]["status"] == "written"
    assert result["weknoraEmbedUrl"] is None
    assert result["verify"]["status"] == "mismatch"
    assert result["ok"] is False
    assert mod._exit_code(result) == 1


def test_dropin_filename_is_not_an_octop_builtin() -> None:
    name = "20-enterprise-dashboard.conf"
    assert name not in {"10-nofile.conf", "15-resource-limits.conf"}
    template = (ROOT / "enterprise" / "octop-ui" / "templates" / name).read_text(encoding="utf-8")
    assert "BindReadOnlyPaths=" in template
    assert "示例" in template
