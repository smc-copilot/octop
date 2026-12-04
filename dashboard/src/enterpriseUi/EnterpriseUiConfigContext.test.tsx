import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { OctopUser } from "../api/modules/auth";

const { userRef, fetchMock } = vi.hoisted(() => ({
  userRef: {
    current: {
      id: 1,
      username: "ada",
      role: "user",
      display_name: "Ada",
      locale: "zh",
      permissions: ["knowledge_bases"],
    } as OctopUser,
  },
  fetchMock: vi.fn(),
}));

vi.mock("../hooks/useCurrentUser", () => ({
  useCurrentUser: () => userRef.current,
}));
vi.mock("./fetchConfig", () => ({
  fetchWeknoraEmbedUrl: (...args: unknown[]) => fetchMock(...args),
}));

import {
  EnterpriseUiConfigProvider,
  useEnterpriseUiConfig,
} from "./EnterpriseUiConfigContext";

function Probe() {
  const value = useEnterpriseUiConfig();
  return (
    <div>
      <span data-testid="status">{value.status}</span>
      <span data-testid="url">{value.embedUrl ?? "none"}</span>
      <span data-testid="enabled">{String(value.knowledgeBasesEnabled)}</span>
    </div>
  );
}

describe("EnterpriseUiConfigProvider", () => {
  beforeEach(() => {
    fetchMock.mockReset();
    userRef.current = {
      id: 1,
      username: "ada",
      role: "user",
      display_name: "Ada",
      locale: "zh",
      permissions: ["knowledge_bases"],
    };
  });

  it("shares one read and hides the entry until a valid URL is ready", async () => {
    let resolveFetch: (url: string | null) => void = () => undefined;
    fetchMock.mockImplementation(
      () =>
        new Promise<string | null>((resolve) => {
          resolveFetch = resolve;
        }),
    );

    render(
      <EnterpriseUiConfigProvider>
        <Probe />
        <Probe />
      </EnterpriseUiConfigProvider>,
    );

    expect(screen.getAllByTestId("status")[0]).toHaveTextContent("loading");
    expect(screen.getAllByTestId("enabled")[0]).toHaveTextContent("false");
    expect(fetchMock).toHaveBeenCalledTimes(1);

    resolveFetch("https://kb.example.com/platform/knowledge-bases");
    await waitFor(() => {
      expect(screen.getAllByTestId("status")[0]).toHaveTextContent("ready");
    });
    expect(screen.getAllByTestId("url")[0]).toHaveTextContent(
      "https://kb.example.com/platform/knowledge-bases",
    );
    expect(screen.getAllByTestId("enabled")[0]).toHaveTextContent("true");
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("clears the previous URL when the signed-in account changes", async () => {
    fetchMock
      .mockResolvedValueOnce("https://kb-a.example.com/kb")
      .mockResolvedValueOnce("https://kb-b.example.com/kb");

    const { rerender } = render(
      <EnterpriseUiConfigProvider>
        <Probe />
      </EnterpriseUiConfigProvider>,
    );

    await waitFor(() => {
      expect(screen.getByTestId("url")).toHaveTextContent(
        "https://kb-a.example.com/kb",
      );
    });

    userRef.current = { ...userRef.current, id: 2, username: "bob" };
    rerender(
      <EnterpriseUiConfigProvider>
        <Probe />
      </EnterpriseUiConfigProvider>,
    );

    await waitFor(() => {
      expect(screen.getByTestId("url")).toHaveTextContent(
        "https://kb-b.example.com/kb",
      );
    });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});
