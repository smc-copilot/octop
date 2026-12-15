"""Resolve admin ``as_user`` / ``as_username`` targets for management APIs."""

from __future__ import annotations

from typing import Any

from octop.infra.errors import ErrorCode, OctopError


def _username_case_equal(left: str, right: str) -> bool:
    return left.strip().casefold() == right.strip().casefold()


def _user_from_case_insensitive_username(server: Any, username: str) -> Any:
    rows = server.services.user_repo.list_by_username_case_insensitive(username)
    if not rows:
        raise OctopError(ErrorCode.NOT_FOUND, f"user {username!r} not found")
    if len(rows) > 1:
        raise OctopError(
            ErrorCode.SLASH_BAD_ARGS,
            "multiple users match this username case-insensitively",
            status=409,
        )
    resolved = server.user_manager.get_by_id(int(rows[0].id))
    if resolved is None:
        raise OctopError(ErrorCode.NOT_FOUND, f"user {username!r} not found")
    return resolved


def resolve_admin_target_user(
    actor: Any,
    server: Any,
    *,
    as_user: int | None = None,
    as_username: str | None = None,
) -> Any:
    """Bearer is the actor; ``as_user`` or ``as_username`` selects the target (admin-only).

    External integrators pass ``as_username`` (employee id); matching is case-insensitive.
    ``as_user`` (numeric id) is exact. Does not change Octop login or user-create rules.
    """
    username = (as_username or "").strip()
    if as_user is not None and username:
        raise OctopError(
            ErrorCode.SLASH_BAD_ARGS,
            "provide as_user or as_username, not both",
            status=400,
        )
    if as_user is None and not username:
        return actor
    if as_user is not None:
        if as_user == actor.id:
            return actor
        if not actor.is_admin:
            raise OctopError(ErrorCode.FORBIDDEN, "as_user requires admin")
        resolved = server.user_manager.get_by_id(as_user)
        if resolved is None:
            raise OctopError(ErrorCode.NOT_FOUND, f"user {as_user} not found")
        return resolved
    if _username_case_equal(username, actor.username):
        return actor
    if not actor.is_admin:
        raise OctopError(ErrorCode.FORBIDDEN, "as_username requires admin")
    return _user_from_case_insensitive_username(server, username)
