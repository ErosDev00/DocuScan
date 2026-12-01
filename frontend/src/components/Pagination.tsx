import { useI18n } from "../i18n";

export function Pagination({ page, pages, onChange }: { page: number; pages: number; onChange: (p: number) => void }) {
  const { t } = useI18n();
  if (pages <= 1) return null;
  return (
    <nav className="pagination" aria-label={t("common.pagination")}>
      <button type="button" className="btn" disabled={page <= 1} onClick={() => onChange(page - 1)}>
        {t("common.previous")}
      </button>
      <span aria-live="polite">{t("common.page_of", { page, pages })}</span>
      <button type="button" className="btn" disabled={page >= pages} onClick={() => onChange(page + 1)}>
        {t("common.next")}
      </button>
    </nav>
  );
}
