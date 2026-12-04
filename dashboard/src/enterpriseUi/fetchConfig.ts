import { publicUrl } from "../utils/publicUrl";
import {
  ENTERPRISE_UI_CONFIG_PATH,
  ENTERPRISE_UI_FETCH_TIMEOUT_MS,
  parseEnterpriseUiConfig,
} from "./config";

function looksLikeHtml(contentType: string, body: string): boolean {
  if (contentType.toLowerCase().includes("text/html")) return true;
  const head = body.trimStart().slice(0, 15).toLowerCase();
  return head.startsWith("<!doctype") || head.startsWith("<html");
}

/**
 * Read the instance config over the current Dashboard prefix.
 * Timeouts, missing files, SPA HTML fallbacks, and invalid JSON all
 * disable only the knowledge-base entry.
 */
export async function fetchWeknoraEmbedUrl(options?: {
  fetchImpl?: typeof fetch;
  timeoutMs?: number;
}): Promise<string | null> {
  const fetchImpl = options?.fetchImpl ?? fetch;
  const timeoutMs = options?.timeoutMs ?? ENTERPRISE_UI_FETCH_TIMEOUT_MS;
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetchImpl(publicUrl(ENTERPRISE_UI_CONFIG_PATH), {
      cache: "no-store",
      signal: controller.signal,
      headers: { Accept: "application/json" },
    });
    if (!response.ok) return null;
    const contentType = response.headers.get("content-type") ?? "";
    const body = await response.text();
    if (looksLikeHtml(contentType, body)) return null;
    let data: unknown;
    try {
      data = JSON.parse(body) as unknown;
    } catch {
      return null;
    }
    return parseEnterpriseUiConfig(data);
  } catch {
    return null;
  } finally {
    window.clearTimeout(timer);
  }
}
