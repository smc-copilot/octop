"""Admin as_user upsert for one custom MCP server."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest

from octop.infra.server import OctopServer
from tests.support.app import octop_client
from tests.support.auth import auth_header, bootstrap_admin, create_user, resolve_user_id

_DATABASE_ENV_KEYS = (
    "OCTOP_DATABASE_URL",
    "OCTOP_DATABASE_DRIVER",
    "OCTOP_DATABASE_SQLITE_PATH",
    "OCTOP_DATABASE_HOST",
    "OCTOP_DATABASE_PORT",
    "OCTOP_DATABASE_NAME",
    "OCTOP_DATABASE_USER",
    "OCTOP_DATABASE_PASSWORD",
)


@pytest.fixture
def _isolate_control_plane_db(monkeypatch: pytest.MonkeyPatch) -> None:
    """Greenfield SQLite: process OCTOP_DATABASE_* would bind a populated Postgres."""
    for key in _DATABASE_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


@pytest.fixture
async def env(
    _isolate_control_plane_db: None,
    tmp_octop_home: Path,
) -> AsyncIterator[tuple[httpx.AsyncClient, OctopServer, dict[str, str]]]:
    async with octop_client(tmp_octop_home) as (client, srv):
        await bootstrap_admin(client, tmp_octop_home)
        auth = await auth_header(client)
        yield client, srv, auth


async def test_upsert_custom_mcp_server_as_user_does_not_replace_map(env):
    c, _, admin_auth = env
    employee_auth = await create_user(c, admin_auth, username="mcp_employee")
    employee_id = await resolve_user_id(c, admin_auth, "mcp_employee")

    seed = await c.put(
        "/api/connectors/custom-mcp",
        headers=employee_auth,
        json={
            "servers": {
                "keep-me": {
                    "transport": "streamable_http",
                    "url": "https://keep.example.com/mcp",
                }
            }
        },
    )
    assert seed.status_code == 200

    created = await c.put(
        "/api/connectors/custom-mcp/servers/weknora?as_username=MCP_EMPLOYEE",
        headers=admin_auth,
        json={
            "url": "https://kb.example.com/mcp/ep1",
            "token": "secret-token",
            "display_name": "知识库",
        },
    )
    assert created.status_code == 200, created.text
    employee_servers = created.json()["servers"]
    assert set(employee_servers) == {"keep-me", "weknora"}
    assert employee_servers["weknora"]["display_name"] == "知识库"
    assert employee_servers["weknora"]["url"] == "https://kb.example.com/mcp/ep1"
    dumped = json.dumps(created.json())
    assert "secret-token" not in dumped

    admin_own = await c.get("/api/connectors/custom-mcp", headers=admin_auth)
    assert admin_own.status_code == 200
    assert "weknora" not in admin_own.json()["servers"]

    employee_get = await c.get("/api/connectors/custom-mcp", headers=employee_auth)
    assert set(employee_get.json()["servers"]) == {"keep-me", "weknora"}

    rotated = await c.put(
        "/api/connectors/custom-mcp/servers/weknora?as_user=" + str(employee_id),
        headers=admin_auth,
        json={
            "url": "https://kb.example.com/mcp/ep2",
            "token": "rotated-token",
            "display_name": "知识库",
        },
    )
    assert rotated.status_code == 200
    assert set(rotated.json()["servers"]) == {"keep-me", "weknora"}
    assert rotated.json()["servers"]["weknora"]["url"] == "https://kb.example.com/mcp/ep2"
    assert "rotated-token" not in json.dumps(rotated.json())


async def test_upsert_custom_mcp_server_as_user_requires_admin(env):
    c, _, admin_auth = env
    alice_auth = await create_user(c, admin_auth, username="mcp_alice")
    await create_user(c, admin_auth, username="mcp_bob")
    bob_id = await resolve_user_id(c, admin_auth, "mcp_bob")

    denied = await c.put(
        f"/api/connectors/custom-mcp/servers/weknora?as_user={bob_id}",
        headers=alice_auth,
        json={"url": "https://kb.example.com/mcp/ep1", "token": "secret-token"},
    )
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "FORBIDDEN"

    missing_id = await c.put(
        "/api/connectors/custom-mcp/servers/weknora?as_user=999999",
        headers=admin_auth,
        json={"url": "https://kb.example.com/mcp/ep1", "token": "secret-token"},
    )
    assert missing_id.status_code == 404

    missing_name = await c.put(
        "/api/connectors/custom-mcp/servers/weknora?as_username=no_such_employee",
        headers=admin_auth,
        json={"url": "https://kb.example.com/mcp/ep1", "token": "secret-token"},
    )
    assert missing_name.status_code == 404

    both = await c.put(
        "/api/connectors/custom-mcp/servers/weknora?as_user=1&as_username=mcp_bob",
        headers=admin_auth,
        json={"url": "https://kb.example.com/mcp/ep1", "token": "secret-token"},
    )
    assert both.status_code == 400

    stdio = await c.put(
        "/api/connectors/custom-mcp/servers/local-cli",
        headers=alice_auth,
        json={"transport": "stdio", "url": "https://kb.example.com/mcp/ep1", "token": "x"},
    )
    assert stdio.status_code == 400
