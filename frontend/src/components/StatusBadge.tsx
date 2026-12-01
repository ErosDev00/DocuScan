import type { DocumentItem } from "../api/types";
import { useI18n } from "../i18n";

export function StatusBadge({ doc }: { doc: Pick<DocumentItem, "status" | "warnings" | "pages_done" | "page_count"> }) {
  const { t, tp } = useI18n();
  const label =
    doc.status === "completed" && doc.warnings > 0 ? tp("status.completed_warnings", doc.warnings) : t(`status.${doc.status}` as const);
  const showProgress = doc.status === "processing" && doc.page_count;
  return (
    <span className={`badge badge-${doc.status}${doc.status === "completed" && doc.warnings > 0 ? " badge-warn" : ""}`}>
      {label}
      {showProgress ? <span className="badge-progress"> {doc.pages_done}/{doc.page_count}</span> : null}
    </span>
  );
}
