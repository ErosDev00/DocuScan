import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import type { DocumentItem, DocumentList } from "../api/types";
import { Alert } from "../components/Alert";
import { Dialog } from "../components/Dialog";
import { Pagination } from "../components/Pagination";
import { StatusBadge } from "../components/StatusBadge";
import { useI18n, type MessageKey } from "../i18n";
import { errorText } from "../utils/errors";
import { useAsync } from "../utils/useAsync";

const SORTS = ["created_desc", "created_asc", "name_asc", "name_desc", "size_desc", "size_asc", "status"] as const;
const STATUSES = ["pending", "processing", "completed", "failed"] as const;

export function Library() {
  const { t, tp, formatBytes, formatDate } = useI18n();
  const [params, setParams] = useSearchParams();
  const get = (k: string, d = "") => params.get(k) ?? d;
  const page = Math.max(1, Number(get("page", "1")) || 1);
  const [nameInput, setNameInput] = useState(get("q"));
  const [toDelete, setToDelete] = useState<DocumentItem | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const update = (changes: Record<string, string>) => {
    const next = new URLSearchParams(params);
    for (const [k, v] of Object.entries(changes)) (v ? next.set(k, v) : next.delete(k));
    if (!("page" in changes)) next.delete("page");
    setParams(next, { replace: true });
  };

  // Recherche par nom avec temporisation pour ne pas interroger le serveur à chaque frappe.
  const timer = useRef<number>();
  useEffect(() => {
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => {
      if (nameInput !== get("q")) update({ q: nameInput });
    }, 350);
    return () => window.clearTimeout(timer.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [nameInput]);

  const query = {
    q: get("q"), status: get("status"), type: get("type"), folder: get("folder"),
    date_from: get("from") ? `${get("from")}T00:00:00Z` : "", date_to: get("to") ? `${get("to")}T23:59:59Z` : "",
    sort: get("sort", "created_desc"), page, size: 15,
  };
  const key = JSON.stringify(query);
  const list = useAsync((signal) => api<DocumentList>("/documents", { query, signal }), [key], null);
  const folders = useAsync((signal) => api<{ name: string; count: number }[]>("/folders", { signal }), []);
  const active = list.data?.items.some((d) => d.status === "pending" || d.status === "processing") ?? false;

  // Rafraîchissement automatique tant que des documents sont en cours de traitement.
  useEffect(() => {
    if (!active) return;
    const id = window.setInterval(() => list.reload(), 3000);
    return () => window.clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active]);

  const confirmDelete = async () => {
    if (!toDelete) return;
    try {
      await api(`/documents/${toDelete.id}`, { method: "DELETE" });
      setNotice(t("lib.deleted"));
      setActionError(null);
      list.reload();
      folders.reload();
    } catch (e) {
      setActionError(errorText(e, t));
    } finally {
      setToDelete(null);
    }
  };

  const filtered = Boolean(get("q") || get("status") || get("type") || get("folder") || get("from") || get("to"));
  const data = list.data;

  return (
    <>
      <h1>{t("lib.title")}</h1>
      <form className="filters" aria-label={t("lib.filters")} onSubmit={(e) => e.preventDefault()}>
        <div>
          <label htmlFor="f-name">{t("lib.filter_name")}</label>
          <input id="f-name" type="search" value={nameInput} maxLength={200} onChange={(e) => setNameInput(e.target.value)} />
        </div>
        <div>
          <label htmlFor="f-status">{t("lib.filter_status")}</label>
          <select id="f-status" value={get("status")} onChange={(e) => update({ status: e.target.value })}>
            <option value="">{t("common.all")}</option>
            {STATUSES.map((s) => <option key={s} value={s}>{t(`status.${s}` as MessageKey)}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="f-type">{t("lib.filter_type")}</label>
          <select id="f-type" value={get("type")} onChange={(e) => update({ type: e.target.value })}>
            <option value="">{t("common.all")}</option>
            <option value="pdf">{t("type.pdf")}</option>
            <option value="image">{t("type.image")}</option>
          </select>
        </div>
        <div>
          <label htmlFor="f-folder">{t("lib.filter_folder")}</label>
          <select id="f-folder" value={get("folder")} onChange={(e) => update({ folder: e.target.value })}>
            <option value="">{t("common.all")}</option>
            {(folders.data ?? []).map((f) => <option key={f.name} value={f.name}>{f.name} ({f.count})</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="f-from">{t("lib.filter_from")}</label>
          <input id="f-from" type="date" value={get("from")} onChange={(e) => update({ from: e.target.value })} />
        </div>
        <div>
          <label htmlFor="f-to">{t("lib.filter_to")}</label>
          <input id="f-to" type="date" value={get("to")} onChange={(e) => update({ to: e.target.value })} />
        </div>
        <div>
          <label htmlFor="f-sort">{t("lib.sort")}</label>
          <select id="f-sort" value={get("sort", "created_desc")} onChange={(e) => update({ sort: e.target.value })}>
            {SORTS.map((s) => <option key={s} value={s}>{t(`lib.sort.${s}` as MessageKey)}</option>)}
          </select>
        </div>
        {filtered ? (
          <div className="filters-reset">
            <button type="button" className="btn" onClick={() => { setNameInput(""); setParams({}, { replace: true }); }}>
              {t("common.reset")}
            </button>
          </div>
        ) : null}
      </form>

      {notice ? <Alert kind="success">{notice}</Alert> : null}
      {actionError ? <Alert>{actionError}</Alert> : null}
      {list.error ? <Alert>{errorText(list.error, t)} <button className="btn" onClick={list.reload}>{t("common.retry")}</button></Alert> : null}
      {list.loading && !data ? <p role="status">{t("common.loading")}</p> : null}

      {data ? (
        <>
          <p className="muted" aria-live="polite">{tp("common.documents", data.total)}</p>
          {data.items.length === 0 ? (
            <div className="empty">
              <p>{filtered ? t("lib.empty_filtered") : t("lib.empty")}</p>
              {!filtered ? <Link className="btn btn-primary" to="/upload">{t("nav.upload")}</Link> : null}
            </div>
          ) : (
            <div className="table-wrap">
              <table className="table">
                <caption className="sr-only">{t("lib.table_caption")}</caption>
                <thead>
                  <tr>
                    <th scope="col">{t("lib.col.name")}</th>
                    <th scope="col">{t("lib.col.type")}</th>
                    <th scope="col">{t("lib.col.pages")}</th>
                    <th scope="col">{t("lib.col.size")}</th>
                    <th scope="col">{t("lib.col.status")}</th>
                    <th scope="col">{t("lib.col.folder")}</th>
                    <th scope="col">{t("lib.col.date")}</th>
                    <th scope="col">{t("lib.col.actions")}</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((d) => (
                    <tr key={d.id}>
                      <td data-label={t("lib.col.name")} className="cell-name"><Link to={`/documents/${d.id}`}>{d.filename}</Link></td>
                      <td data-label={t("lib.col.type")}>{d.mime_type === "application/pdf" ? t("type.pdf") : t("type.image")}</td>
                      <td data-label={t("lib.col.pages")}>{d.page_count ?? "—"}</td>
                      <td data-label={t("lib.col.size")}>{formatBytes(d.size_bytes)}</td>
                      <td data-label={t("lib.col.status")}>
                        <StatusBadge doc={d} />
                        {d.status === "failed" && d.error ? <div className="field-error small">{d.error.message}</div> : null}
                      </td>
                      <td data-label={t("lib.col.folder")}>{d.folder ?? "—"}</td>
                      <td data-label={t("lib.col.date")}>{formatDate(d.created_at)}</td>
                      <td data-label={t("lib.col.actions")} className="cell-actions">
                        <Link className="btn" to={`/documents/${d.id}`}>{t("common.open")}</Link>
                        <button type="button" className="btn btn-danger" aria-label={`${t("common.delete")} ${d.filename}`} onClick={() => setToDelete(d)}>
                          {t("common.delete")}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <Pagination page={data.page} pages={data.pages} onChange={(p) => update({ page: String(p) })} />
        </>
      ) : null}

      <Dialog open={toDelete !== null} title={t("lib.delete_title")} onClose={() => setToDelete(null)}>
        <p>{t("lib.delete_text", { name: toDelete?.filename ?? "" })}</p>
        <div className="actions">
          <button type="button" className="btn" onClick={() => setToDelete(null)}>{t("common.cancel")}</button>
          <button type="button" className="btn btn-danger" onClick={() => void confirmDelete()}>{t("common.delete")}</button>
        </div>
      </Dialog>
    </>
  );
}
