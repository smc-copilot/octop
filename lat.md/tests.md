# Tests

Executable specifications linked from unit tests via `@lat` comments. Add `require-code-mention` frontmatter when every leaf section must have a matching code ref.

Market catalog policy specs were removed with the `cursor/market-policy-1102` revert; reintroduce them when that feature lands again.

## OIDC claim preserves Octop display_name

First OIDC bind matches `preferred_username` to a pre-created user and leaves that user's `display_name` unchanged even when the IdP sends a `name` claim.

## OIDC UserInfo HTTP error still completes login

When Casdoor UserInfo returns HTTP 400, the OIDC callback must fall through to get-user and finish login instead of raising INTERNAL_ERROR.

## Admin as_user custom MCP upsert

Admin JWT plus `as_user` upserts one Streamable HTTP custom MCP onto the target user without replacing that user's other servers or writing the connector onto the admin.
