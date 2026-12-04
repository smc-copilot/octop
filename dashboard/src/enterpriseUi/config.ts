/**
 * Instance-private enterprise UI config. The Octop process does not read
 * this file; the dashboard fetches it at runtime from the same origin.
 */

export const ENTERPRISE_UI_CONFIG_PATH = "enterprise-ui/config.json";
export const ENTERPRISE_UI_FETCH_TIMEOUT_MS = 5000;

export type EnterpriseUiConfigJson = {
  weknoraEmbedUrl: string | null;
};

/** Trimmed absolute http(s) URL, or null when the value must disable the entry. */
export function parseWeknoraEmbedUrl(raw: unknown): string | null {
  if (typeof raw !== "string") return null;
  const trimmed = raw.trim();
  if (!trimmed) return null;
  if (/\s/.test(trimmed)) return null;
  let parsed: URL;
  try {
    parsed = new URL(trimmed);
  } catch {
    return null;
  }
  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") return null;
  if (parsed.username !== "" || parsed.password !== "") return null;
  if (!parsed.hostname) return null;
  return trimmed;
}

/**
 * Fail-closed: missing fields, extra-type payloads, null, or an invalid
 * address all disable the knowledge-base entry.
 */
export function parseEnterpriseUiConfig(data: unknown): string | null {
  if (data === null || typeof data !== "object" || Array.isArray(data)) {
    return null;
  }
  if (!Object.prototype.hasOwnProperty.call(data, "weknoraEmbedUrl")) {
    return null;
  }
  const value = (data as EnterpriseUiConfigJson).weknoraEmbedUrl;
  if (value === null) return null;
  return parseWeknoraEmbedUrl(value);
}

export function isKnowledgeBaseEntryEnabled(
  status: "loading" | "ready",
  embedUrl: string | null,
): boolean {
  return status === "ready" && embedUrl !== null;
}
