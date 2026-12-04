import { Button, Spin } from "antd";
import { ExternalLink, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import NotFoundPage from "../../components/NotFoundPage";
import PageLoading from "../../components/PageLoading";
import { useEnterpriseUiConfig } from "../../enterpriseUi/EnterpriseUiConfigContext";
import styles from "./index.module.less";

/** Hide the overlay even if the cross-origin frame never fires `load`. */
const LOADING_HINT_MS = 12_000;

export function WeKnoraEmbedFrame({ url }: { url: string }) {
  const { t } = useTranslation();
  const [frameNonce, setFrameNonce] = useState(0);
  const [showLoading, setShowLoading] = useState(true);

  useEffect(() => {
    setShowLoading(true);
    const timer = window.setTimeout(
      () => setShowLoading(false),
      LOADING_HINT_MS,
    );
    return () => window.clearTimeout(timer);
  }, [url, frameNonce]);

  const reload = useCallback(() => {
    setFrameNonce((n) => n + 1);
  }, []);

  const openNewTab = useCallback(() => {
    window.open(url, "_blank", "noopener,noreferrer");
  }, [url]);

  return (
    <div className={styles.wrap}>
      <div className={styles.toolbar}>
        <h1 className={styles.title}>{t("nav.knowledgeBases")}</h1>
        <div className={styles.actions}>
          <Button
            size="small"
            icon={<RefreshCw size={14} strokeWidth={1.8} />}
            onClick={reload}
          >
            {t("knowledgeBases.embedReload")}
          </Button>
          <Button
            size="small"
            icon={<ExternalLink size={14} strokeWidth={1.8} />}
            onClick={openNewTab}
          >
            {t("knowledgeBases.embedOpenNewTab")}
          </Button>
        </div>
      </div>
      <div className={styles.stage}>
        {showLoading ? (
          <div className={styles.loading} role="status">
            <Spin />
            <span>{t("knowledgeBases.embedLoading")}</span>
          </div>
        ) : null}
        <iframe
          key={frameNonce}
          className={styles.frame}
          title={t("knowledgeBases.embedIframeTitle")}
          src={url}
          onLoad={() => setShowLoading(false)}
        />
      </div>
    </div>
  );
}

/**
 * `/knowledge-bases` after RequirePermission. Valid config → iframe;
 * missing/invalid config → the existing not-found view. Native `?kb=&doc=`
 * query params are not forwarded.
 */
export default function KnowledgeBasesRoute() {
  const { status, embedUrl } = useEnterpriseUiConfig();
  if (status === "loading") return <PageLoading />;
  if (!embedUrl) return <NotFoundPage />;
  return <WeKnoraEmbedFrame url={embedUrl} />;
}
