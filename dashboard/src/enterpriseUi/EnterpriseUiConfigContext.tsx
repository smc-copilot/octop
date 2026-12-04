import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { useCurrentUser } from "../hooks/useCurrentUser";
import { isKnowledgeBaseEntryEnabled } from "./config";
import { fetchWeknoraEmbedUrl } from "./fetchConfig";

export type EnterpriseUiConfigValue = {
  status: "loading" | "ready";
  embedUrl: string | null;
  knowledgeBasesEnabled: boolean;
};

const DEFAULT_VALUE: EnterpriseUiConfigValue = {
  status: "ready",
  embedUrl: null,
  knowledgeBasesEnabled: false,
};

const EnterpriseUiConfigContext = createContext<EnterpriseUiConfigValue | null>(
  null,
);

/**
 * One shared read per page. Switching the signed-in account clears the
 * previous URL so a stale iframe cannot linger.
 */
export function EnterpriseUiConfigProvider({
  children,
}: {
  children: ReactNode;
}) {
  const user = useCurrentUser();
  const identity = user ? `${user.id}:${user.username}` : "";
  const [status, setStatus] = useState<"loading" | "ready">(
    identity ? "loading" : "ready",
  );
  const [embedUrl, setEmbedUrl] = useState<string | null>(null);

  useEffect(() => {
    if (!identity) {
      setStatus("ready");
      setEmbedUrl(null);
      return;
    }
    let cancelled = false;
    setStatus("loading");
    setEmbedUrl(null);
    void fetchWeknoraEmbedUrl().then((url) => {
      if (cancelled) return;
      setEmbedUrl(url);
      setStatus("ready");
    });
    return () => {
      cancelled = true;
    };
  }, [identity]);

  const value = useMemo<EnterpriseUiConfigValue>(
    () => ({
      status,
      embedUrl,
      knowledgeBasesEnabled: isKnowledgeBaseEntryEnabled(status, embedUrl),
    }),
    [status, embedUrl],
  );

  return (
    <EnterpriseUiConfigContext.Provider value={value}>
      {children}
    </EnterpriseUiConfigContext.Provider>
  );
}

export function useEnterpriseUiConfig(): EnterpriseUiConfigValue {
  return useContext(EnterpriseUiConfigContext) ?? DEFAULT_VALUE;
}
