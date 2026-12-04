import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

const { configRef } = vi.hoisted(() => ({
  configRef: {
    current: {
      status: "ready" as "loading" | "ready",
      embedUrl: "https://kb.example.com/platform/knowledge-bases" as
        | string
        | null,
      knowledgeBasesEnabled: true,
    },
  },
}));

vi.mock("../../enterpriseUi/EnterpriseUiConfigContext", () => ({
  useEnterpriseUiConfig: () => configRef.current,
}));

vi.mock("../../components/PageLoading", () => ({
  default: () => <div data-testid="page-loading" />,
}));

vi.mock("../../components/NotFoundPage", () => ({
  default: () => <div data-testid="not-found" />,
}));

import KnowledgeBasesRoute, { WeKnoraEmbedFrame } from "./index";

describe("WeKnoraEmbedFrame", () => {
  beforeEach(() => {
    vi.stubGlobal("open", vi.fn());
  });

  it("embeds the configured URL and ignores native citation query params", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/knowledge-bases?kb=kb1&doc=d1"]}>
        <WeKnoraEmbedFrame url="https://kb.example.com/platform/knowledge-bases" />
      </MemoryRouter>,
    );

    const frame = screen.getByTitle("knowledgeBases.embedIframeTitle");
    expect(frame).toHaveAttribute(
      "src",
      "https://kb.example.com/platform/knowledge-bases",
    );
    expect(frame.getAttribute("src")).not.toContain("kb=");
    expect(screen.getByRole("status")).toBeInTheDocument();

    await user.click(
      screen.getByRole("button", { name: "knowledgeBases.embedReload" }),
    );
    const reloaded = screen.getByTitle("knowledgeBases.embedIframeTitle");
    expect(reloaded).toHaveAttribute(
      "src",
      "https://kb.example.com/platform/knowledge-bases",
    );

    await user.click(
      screen.getByRole("button", { name: "knowledgeBases.embedOpenNewTab" }),
    );
    expect(window.open).toHaveBeenCalledWith(
      "https://kb.example.com/platform/knowledge-bases",
      "_blank",
      "noopener,noreferrer",
    );
  });
});

describe("KnowledgeBasesRoute", () => {
  it("waits, then shows the iframe or the existing not-found view", () => {
    configRef.current = {
      status: "loading",
      embedUrl: null,
      knowledgeBasesEnabled: false,
    };
    const { rerender } = render(
      <MemoryRouter>
        <KnowledgeBasesRoute />
      </MemoryRouter>,
    );
    expect(screen.getByTestId("page-loading")).toBeInTheDocument();
    expect(screen.queryByTitle("knowledgeBases.embedIframeTitle")).toBeNull();

    configRef.current = {
      status: "ready",
      embedUrl: null,
      knowledgeBasesEnabled: false,
    };
    rerender(
      <MemoryRouter>
        <KnowledgeBasesRoute />
      </MemoryRouter>,
    );
    expect(screen.getByTestId("not-found")).toBeInTheDocument();
    expect(screen.queryByTitle("knowledgeBases.embedIframeTitle")).toBeNull();

    configRef.current = {
      status: "ready",
      embedUrl: "https://kb.example.com/platform/knowledge-bases",
      knowledgeBasesEnabled: true,
    };
    rerender(
      <MemoryRouter>
        <KnowledgeBasesRoute />
      </MemoryRouter>,
    );
    expect(
      screen.getByTitle("knowledgeBases.embedIframeTitle"),
    ).toHaveAttribute("src", "https://kb.example.com/platform/knowledge-bases");
  });
});

describe("native knowledge-bases module", () => {
  it("keeps the upstream page source in the tree", async () => {
    const { existsSync } = await import("node:fs");
    const path = await import("node:path");
    const nativePage = path.join(__dirname, "../KnowledgeBases/index.tsx");
    expect(existsSync(nativePage)).toBe(true);
  });
});
