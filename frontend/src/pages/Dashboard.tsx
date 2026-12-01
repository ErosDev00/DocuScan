import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import type { MyStats } from "../api/types";
import { Alert } from "../components/Alert";
import { useI18n } from "../i18n";
import { errorText } from "../utils/errors";
import { useAsync } from "../utils/useAsync";

export function Dashboard() {
  const { t, tp, formatBytes, formatNumber, formatDate } = useI18n();
  const navigate = useNavigate();
  const stats = useAsync((signal) => api<MyStats>("/stats", { signal }), [], 5000);
  const [q, setQ] = useState("");

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (q.trim()) navigate(`/search?q=${encodeURIComponent(q.trim())}`);
  };

  const s = stats.data;
  const used = s?.storage.used_bytes ?? 0;
  const quota = (s?.storage.quota_mb ?? 0) * 1024 * 1024;

  return (
    <>
      <h1>{t("dash.title")}</h1>
      <p className="lead">{t("dash.welcome")}</p>
      {stats.error ? <Alert>{errorText(stats.error, t)}</Alert> : null}

      <form className="quick-search" role="search" onSubmit={submit}>
        <label htmlFor="quick-q">{t("dash.quick_search")}</label>
        <div className="row">
          <input id="quick-q" type="search" maxLength={200} value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("search.placeholder")} />
          <button className="btn btn-primary" type="submit">
            {t("search.button")}
          </button>
        </div>
        <p className="hint">{t("search.syntax")}</p>
      </form>

      {s && s.documents.total === 0 ? (
        <section className="empty">
          <h2>{t("dash.empty_title")}</h2>
          <p>{t("dash.empty_text")}</p>
          <Link className="btn btn-primary" to="/upload">
            {t("dash.import_first")}
          </Link>
        </section>
      ) : (
        <section aria-label={t("dash.title")}>
          <div className="cards">
            <div className="card">
              <span className="card-label">{t("dash.documents")}</span>
              <span className="card-value">{formatNumber(s?.documents.total ?? 0)}</span>
            </div>
            <div className="card">
              <span className="card-label">{t("dash.processing")}</span>
              <span className="card-value">{formatNumber((s?.documents.processing ?? 0) + (s?.documents.pending ?? 0))}</span>
            </div>
            <div className="card">
              <span className="card-label">{t("dash.failed")}</span>
              <span className="card-value">{formatNumber(s?.documents.failed ?? 0)}</span>
            </div>
            <div className="card">
              <span className="card-label">{t("dash.pages")}</span>
              <span className="card-value">{formatNumber(s?.pages_indexed ?? 0)}</span>
            </div>
            <div className="card card-wide">
              <span className="card-label">{t("dash.storage")}</span>
              <span className="card-value small">{t("dash.storage_used", { used: formatBytes(used), quota: formatBytes(quota) })}</span>
              <progress value={used} max={Math.max(quota, 1)} aria-label={t("dash.storage")} />
            </div>
          </div>

          <h2>{t("dash.recent_failures")}</h2>
          {s && s.recent_failures.length > 0 ? (
            <ul className="plain-list">
              {s.recent_failures.map((f) => (
                <li key={f.id}>
                  <Link to={`/documents/${f.id}`}>{f.filename}</Link>
                  <span className="muted"> — {f.error?.message ?? t("status.failed")} ({formatDate(f.updated_at)})</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted">{t("dash.no_failures")}</p>
          )}
          <p>
            <Link className="btn" to="/documents">
              {t("dash.see_library")} ({tp("common.documents", s?.documents.total ?? 0)})
            </Link>
          </p>
        </section>
      )}
    </>
  );
}
