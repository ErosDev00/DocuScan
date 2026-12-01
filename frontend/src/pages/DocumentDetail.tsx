import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api, fileUrl } from "../api/client";
import type { DocumentItem, PageContent, PageMeta, SearchResponse } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { Alert } from "../components/Alert";
import { Dialog } from "../components/Dialog";
import { Marked } from "../components/Marked";
import { StatusBadge } from "../components/StatusBadge";
import { useI18n } from "../i18n";
import { errorText } from "../utils/errors";
import { useAsync } from "../utils/useAsync";

export function DocumentDetail() {
  const { id = "" } = useParams();
  const { t, tp, formatBytes, formatDate } = useI18n();
  const { config } = useAuth();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const page = Math.max(1, Number(params.get("page") ?? "1") || 1);
  const q = (params.get("q") ?? "").trim();

  const [polling, setPolling] = useState(false);
  const doc = useAsync((signal) => api<DocumentItem>(`/documents/${id}`, { signal }), [id], polling ? 2000 : null);
  const status = doc.data?.status;
  useEffect(() => setPolling(status === "pending" || status === "processing"), [status]);

  const ready = status === "completed";
  const pagesMeta = useAsync((signal) => (ready ? api<PageMeta[]>(`/documents/${id}/pages`, { signal }) : Promise.resolve([] as PageMeta[])), [id, ready, doc.data?.updated_at]);
  const content = useAsync(
    (signal) => (ready ? api<PageContent>(`/documents/${id}/pages/${page}`, { query: { q }, signal }) : Promise.resolve(null)),
    [id, page, q, ready, doc.data?.updated_at],
  );
  const inDoc = useAsync(
    (signal) => (ready && q ? api<SearchResponse>("/search", { query: { q, document_id: id, size: 50, sort: "date" }, signal }) : Promise.resolve(null)),
    [id, q, ready],
  );

  const [qInput, setQInput] = useState(q);
  useEffect(() => setQInput(q), [q]);
  const [jump, setJump] = useState(String(page));
  useEffect(() => setJump(String(page)), [page]);
  const [folderEdit, setFolderEdit] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [reprocessOpen, setReprocessOpen] = useState(false);
  const [forceOcr, setForceOcr] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const setParam = (changes: Record<string, string>) => {
    const next = new URLSearchParams(params);
    for (const [k, v] of Object.entries(changes)) (v ? next.set(k, v) : next.delete(k));
    setParams(next, { replace: true });
  };

  if (doc.error?.status === 404) {
    return (
      <>
        <Alert>{t("doc.not_found")}</Alert>
        <Link className="btn" to="/documents">{t("doc.back")}</Link>
      </>
    );
  }
  const d = doc.data;
  if (!d) return doc.error ? <Alert>{errorText(doc.error, t)}</Alert> : <p role="status">{t("common.loading")}</p>;

  const isPdf = d.mime_type === "application/pdf";
  const total = d.page_count ?? 0;
  const goTo = (n: number) => setParam({ page: String(Math.min(Math.max(1, n), Math.max(total, 1))) });
  const warnPages = (pagesMeta.data ?? []).filter((p) => p.warning);

  const saveFolder = async (e: FormEvent) => {
    e.preventDefault();
    try {
      const updated = await api<DocumentItem>(`/documents/${id}`, { method: "PATCH", body: { folder: (folderEdit ?? "").trim() || null } });
      doc.setData(updated);
      setFolderEdit(null);
      setNotice(t("common.saved"));
    } catch (err) {
      setActionError(errorText(err, t));
    }
  };
  const doReprocess = async () => {
    try {
      const updated = await api<DocumentItem>(`/documents/${id}/reprocess`, { method: "POST", body: { force_ocr: forceOcr } });
      doc.setData(updated);
      setNotice(t("doc.reprocess_started"));
      setActionError(null);
      setPolling(true);
    } catch (err) {
      setActionError(errorText(err, t));
    } finally {
      setReprocessOpen(false);
    }
  };
  const doDelete = async () => {
    try {
      await api(`/documents/${id}`, { method: "DELETE" });
      navigate("/documents", { replace: true });
    } catch (err) {
      setActionError(errorText(err, t));
      setConfirmDelete(false);
    }
  };

  return (
    <>
      <p><Link to="/documents">← {t("doc.back")}</Link></p>
      <div className="doc-head">
        <h1 className="doc-title">{d.filename}</h1>
        <StatusBadge doc={d} />
      </div>
      {notice ? <Alert kind="success">{notice}</Alert> : null}
      {actionError ? <Alert>{actionError}</Alert> : null}

      <div className="actions">
        <a className="btn" href={fileUrl(d.id, true)}>{t("doc.download_original")}</a>
        {d.status !== "pending" && d.status !== "processing" ? (
          <button type="button" className="btn" onClick={() => setReprocessOpen(true)}>{t("doc.reprocess")}</button>
        ) : null}
        <button type="button" className="btn btn-danger" onClick={() => setConfirmDelete(true)}>{t("common.delete")}</button>
      </div>

      {d.status === "failed" ? (
        <Alert>
          <strong>{t("doc.error_title")}</strong>
          <div>{d.error?.message}</div>
        </Alert>
      ) : null}
      {d.status === "pending" || d.status === "processing" ? (
        <div className="progress-box" role="status">
          <progress value={d.pages_done} max={Math.max(total, 1)} aria-label={t("status.processing")} />
          <span>{total ? t("doc.progress", { done: d.pages_done, total }) : t("doc.progress_unknown")}</span>
        </div>
      ) : null}

      <div className="doc-layout">
        <section className="doc-side" aria-labelledby="meta-title">
          <h2 id="meta-title">{t("doc.meta")}</h2>
          <dl className="meta">
            <dt>{t("doc.meta.type")}</dt><dd>{isPdf ? t("type.pdf") : t("type.image")}</dd>
            <dt>{t("doc.meta.size")}</dt><dd>{formatBytes(d.size_bytes)}</dd>
            <dt>{t("doc.meta.pages")}</dt><dd>{d.page_count ?? "—"}</dd>
            <dt>{t("doc.meta.language")}</dt><dd>{d.language}</dd>
            <dt>{t("doc.meta.imported")}</dt><dd>{formatDate(d.created_at)}</dd>
            <dt>{t("doc.meta.folder")}</dt>
            <dd>
              {folderEdit === null ? (
                <>
                  {d.folder ?? <span className="muted">{t("doc.folder_none")}</span>}{" "}
                  <button type="button" className="link-btn" onClick={() => setFolderEdit(d.folder ?? "")}>{t("doc.folder_edit")}</button>
                </>
              ) : (
                <form className="inline-form" onSubmit={saveFolder}>
                  <label htmlFor="folder-edit" className="sr-only">{t("doc.meta.folder")}</label>
                  <input id="folder-edit" maxLength={80} value={folderEdit} onChange={(e) => setFolderEdit(e.target.value)} />
                  <button className="btn btn-primary" type="submit">{t("common.save")}</button>
                  <button className="btn" type="button" onClick={() => setFolderEdit(null)}>{t("common.cancel")}</button>
                </form>
              )}
            </dd>
            <dt>{t("doc.meta.fingerprint")}</dt><dd className="mono">{d.sha256.slice(0, 16)}…</dd>
          </dl>

          {ready ? (
            <>
              <h2>{t("doc.search_in")}</h2>
              <form role="search" className="inline-form" onSubmit={(e) => { e.preventDefault(); setParam({ q: qInput.trim() }); }}>
                <label htmlFor="in-doc-q" className="sr-only">{t("doc.search_in")}</label>
                <input id="in-doc-q" type="search" maxLength={200} value={qInput} placeholder={t("doc.search_in_placeholder")} onChange={(e) => setQInput(e.target.value)} />
                <button className="btn" type="submit">{t("search.button")}</button>
              </form>
              {q && inDoc.data ? (
                inDoc.data.total > 0 ? (
                  <>
                    <p className="muted">{t("doc.search_in_hits", { q })} — {tp("common.pages", inDoc.data.total)}</p>
                    <ul className="page-chips">
                      {inDoc.data.items.map((h) => (
                        <li key={h.page_number}>
                          <button type="button" className={`chip${h.page_number === page ? " active" : ""}`} onClick={() => goTo(h.page_number)}>{h.page_number}</button>
                        </li>
                      ))}
                    </ul>
                  </>
                ) : <p className="muted">{t("doc.search_in_none", { q })}</p>
              ) : null}
              {warnPages.length > 0 ? (
                <>
                  <h2>{t("doc.pages_with_warning")}</h2>
                  <ul className="plain-list">
                    {warnPages.map((p) => (
                      <li key={p.page_number}>
                        <button type="button" className="link-btn" onClick={() => goTo(p.page_number)}>{t("search.page_label", { page: p.page_number })}</button>
                        <span className="muted"> — {p.warning?.message}</span>
                      </li>
                    ))}
                  </ul>
                </>
              ) : null}
            </>
          ) : null}
        </section>

        <section className="doc-preview" aria-labelledby="preview-title">
          <h2 id="preview-title">{t("doc.preview")}</h2>
          {isPdf ? (
            <iframe key={`${id}-${page}`} title={t("doc.preview_title", { name: d.filename })} src={`${fileUrl(d.id)}#page=${page}`} className="preview-frame">
              {t("doc.pdf_fallback")}
            </iframe>
          ) : (
            <img src={fileUrl(d.id)} alt={t("doc.preview_title", { name: d.filename })} className="preview-img" />
          )}
        </section>

        <section className="doc-text" aria-labelledby="text-title">
          <h2 id="text-title">{t("doc.text")}</h2>
          {!ready ? (
            <p className="muted">{t("doc.no_pages_yet")}</p>
          ) : (
            <>
              <div className="page-nav" role="group" aria-label={t("doc.page_nav")}>
                <button type="button" className="btn" disabled={page <= 1} onClick={() => goTo(page - 1)} aria-label={t("doc.prev_page")}>‹</button>
                <form onSubmit={(e) => { e.preventDefault(); goTo(Number(jump) || 1); }} className="inline-form">
                  <label htmlFor="jump">{t("doc.go_to_page")}</label>
                  <input id="jump" type="number" min={1} max={Math.max(total, 1)} value={jump} onChange={(e) => setJump(e.target.value)} />
                  <span>/ {total}</span>
                </form>
                <button type="button" className="btn" disabled={page >= total} onClick={() => goTo(page + 1)} aria-label={t("doc.next_page")}>›</button>
              </div>
              {content.error ? <Alert>{errorText(content.error, t)}</Alert> : null}
              {content.data ? (
                <>
                  <p className="page-info">
                    <span className="chip static">{t(content.data.method === "native" ? "doc.method.native" : "doc.method.ocr")}</span>
                    {content.data.ocr_confidence !== null ? <span className="chip static">{t("doc.confidence", { value: Math.round(content.data.ocr_confidence) })}</span> : null}
                    {content.data.warning ? <span className="chip warn">{content.data.warning.message}</span> : null}
                  </p>
                  {content.data.text.trim() ? (
                    <pre className="page-text" lang={d.language.startsWith("eng") ? "en" : "fr"} tabIndex={0}>
                      <Marked text={content.data.highlighted ?? content.data.text} />
                    </pre>
                  ) : <p className="muted">{t("doc.no_text")}</p>}
                </>
              ) : null}
            </>
          )}
        </section>
      </div>

      <Dialog open={confirmDelete} title={t("lib.delete_title")} onClose={() => setConfirmDelete(false)}>
        <p>{t("lib.delete_text", { name: d.filename })}</p>
        <div className="actions">
          <button type="button" className="btn" onClick={() => setConfirmDelete(false)}>{t("common.cancel")}</button>
          <button type="button" className="btn btn-danger" onClick={() => void doDelete()}>{t("common.delete")}</button>
        </div>
      </Dialog>
      <Dialog open={reprocessOpen} title={t("doc.reprocess_title")} onClose={() => setReprocessOpen(false)}>
        <p>{t("doc.reprocess_text")}</p>
        {isPdf && config ? (
          <label className="checkbox"><input type="checkbox" checked={forceOcr} onChange={(e) => setForceOcr(e.target.checked)} /> {t("doc.force_ocr")}</label>
        ) : null}
        <div className="actions">
          <button type="button" className="btn" onClick={() => setReprocessOpen(false)}>{t("common.cancel")}</button>
          <button type="button" className="btn btn-primary" onClick={() => void doReprocess()}>{t("doc.reprocess")}</button>
        </div>
      </Dialog>
    </>
  );
}
