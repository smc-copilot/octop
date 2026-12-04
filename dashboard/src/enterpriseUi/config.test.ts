import { describe, expect, it } from "vitest";
import {
  isKnowledgeBaseEntryEnabled,
  parseEnterpriseUiConfig,
  parseWeknoraEmbedUrl,
} from "./config";

describe("parseWeknoraEmbedUrl", () => {
  it("accepts trimmed absolute http(s) URLs", () => {
    expect(
      parseWeknoraEmbedUrl(
        "  http://kb.superic.com:8088/platform/knowledge-bases  ",
      ),
    ).toBe("http://kb.superic.com:8088/platform/knowledge-bases");
    expect(parseWeknoraEmbedUrl("https://kb.example.com/kb")).toBe(
      "https://kb.example.com/kb",
    );
  });

  it("rejects empty, relative, credentialed, and non-http values", () => {
    expect(parseWeknoraEmbedUrl(null)).toBeNull();
    expect(parseWeknoraEmbedUrl("")).toBeNull();
    expect(parseWeknoraEmbedUrl("   ")).toBeNull();
    expect(parseWeknoraEmbedUrl("/platform/knowledge-bases")).toBeNull();
    expect(parseWeknoraEmbedUrl("kb.example.com/kb")).toBeNull();
    expect(parseWeknoraEmbedUrl("ftp://kb.example.com/kb")).toBeNull();
    expect(
      parseWeknoraEmbedUrl("http://user:pass@kb.example.com/kb"),
    ).toBeNull();
    expect(parseWeknoraEmbedUrl("http://kb.example.com:999999/kb")).toBeNull();
    expect(parseWeknoraEmbedUrl("javascript:alert(1)")).toBeNull();
    expect(
      parseWeknoraEmbedUrl("http://kb.example.com/kb # comment"),
    ).toBeNull();
    expect(
      parseWeknoraEmbedUrl("http://kb.example.com/path with spaces"),
    ).toBeNull();
  });
});

describe("parseEnterpriseUiConfig", () => {
  it("reads a valid weknoraEmbedUrl", () => {
    expect(
      parseEnterpriseUiConfig({
        weknoraEmbedUrl: "https://kb.example.com/platform/knowledge-bases",
      }),
    ).toBe("https://kb.example.com/platform/knowledge-bases");
  });

  it("fails closed on null, missing fields, HTML-shaped payloads, and bad JSON shapes", () => {
    expect(parseEnterpriseUiConfig({ weknoraEmbedUrl: null })).toBeNull();
    expect(parseEnterpriseUiConfig({})).toBeNull();
    expect(
      parseEnterpriseUiConfig({ url: "https://kb.example.com" }),
    ).toBeNull();
    expect(parseEnterpriseUiConfig(null)).toBeNull();
    expect(parseEnterpriseUiConfig(["https://kb.example.com"])).toBeNull();
    expect(
      parseEnterpriseUiConfig({ weknoraEmbedUrl: "/relative" }),
    ).toBeNull();
  });
});

describe("isKnowledgeBaseEntryEnabled", () => {
  it("stays off while loading and when the URL is missing", () => {
    expect(
      isKnowledgeBaseEntryEnabled(
        "loading",
        "https://kb.example.com/platform/knowledge-bases",
      ),
    ).toBe(false);
    expect(isKnowledgeBaseEntryEnabled("ready", null)).toBe(false);
    expect(
      isKnowledgeBaseEntryEnabled(
        "ready",
        "https://kb.example.com/platform/knowledge-bases",
      ),
    ).toBe(true);
  });
});
