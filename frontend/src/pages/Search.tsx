import { useEffect, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import type { SearchResponse } from "../api/types";
import { Alert } from "../components/Alert";
import { Marked } from "../components/Marked";
import { Pagination } from "../components/Pagination";
import { useI18n, type MessageKey } from "../i18n";
import { errorText } from "../utils/errors";
import { useAsync } from "../utils/useAsync";

export function SearchPage() {
  const { t, tp, formatDate } = useI18n();
  const [params, setParams] = useSearchParams();
  const get = (k: string, d = "") => params.get(k) ?? d;
  const q = get("q").trim();
  const page = Math.max(1, Number(get("page", "1")) || 1);
  const [input, setInput] = useState(get("q"));
  useEffect(() => setInput(get("q")), [params]); // eslint-disable-line react-hooks/exhaustive-deps

  const folders = useAsync((signal) => api<{ name: string; count: number }[]>("/folders", { signal }), []);
  const query = {
    q, sort: get("sort", "relevance"), type: get("type"), folder: get("folder"),
    date_from: get("from") ? `${get("from")}T00:00:00Z` : "", date_to: get("to") ? `${get("to")}T23:59:59Z` : "",
    page, size: 10,
  };
  const results = useAsync(
    (signal) => (q ? api<SearchResponse>("/search", { query, signal }) : Promise.resolve(null)),
    [JSON.stringify(query)],
  );

  const update = (changes: Record<string, string>) => {
    const next = new URLSearchParams(params);
    for (const [k, v] of Object.entries(changes)) (v ? next.set(k, v) : next.delete(k));
    if (!("page" in changes)) next.delete("page");
    setParams(next);
  };
  const submit = (e: FormEvent) => {
    e.preventDefault();
    update({ q: input.trim() });
  };

  const data = results.data;
  const hasFilters = Boolean(get("type") || get("folder") || get("from") || get("to"));

  return (
    <>
      <h1>{t("search.title")}</h1>
      <form role="search" className="search-form" onSubmit={submit}>
        <label htmlFor="search-q" className="sr-only">{t("search.label")}</label>
        <div className="row">
          <input id="search-q" type="search" maxLength={200} value={input} placeholder={t("search.placeholder")} onChange={(e) => setInput(e.target.value)} />
          <button type="submit" className="btn btn-primary">{t("search.button")}</button>
        </div>
        <p className="hint">{t("search.syntax")}</p>
        <details className="filters-box" open={hasFilters}>
          <summary>{t("search.filters")}</summary>
          <div className="filters">
            <div>
              <label htmlFor="s-sort">{t("search.sort")}</label>
              <select id="s-sort" value={get("sort", "relevance")} onChange={(e) => update({ sort: e.target.value })}>
                <option value="relevance">{t("search.sort.relevance")}</option>
                <option value="date">{t("search.sort.date")}</option>
              </select>
            </div>
            <div>
              <label htmlFor="s-type">{t("lib.filter_type")}</label>
              <select id="s-type" value={get("type")} onChange={(e) => update({ type: e.target.value })}>
                <option value="">{t("common.all")}</option>
                <option value="pdf">{t("type.pdf")}</option>
                <option value="image">{t("type.image")}</option>
              </select>
            </div>
            <div>
              <label htmlFor="s-folder">{t("lib.filter_folder")}</label>
              <select id="s-folder" value={get("folder")} onChange={(e) => update({ folder: e.target.value })}>
                <option value="">{t("common.all")}</option>
                {(folders.data ?? []).map((f) => <option key={f.name} value={f.name}>{f.name}</option>)}
              </select>
            </div>
            <div>
              <label htmlFor="s-from">{t("lib.filter_from")}</label>
              <input id="s-from" type="date" value={get("from")} onChange={(e) => update({ from: e.target.value })} />
            </div>
            <div>
              <label htmlFor="s-to">{t("lib.filter_to")}</label>
              <input id="s-to" type="date" value={get("to")} onChange={(e) => update({ to: e.target.value })} />
            </div>
          </div>
        </details>
      </form>

      {!q ? <p className="muted">{t("search.no_query")}</p> : null}
      {results.error ? <Alert>{results.error.code === "INVALID_QUERY" ? t("search.invalid") : errorText(results.error, t)}</Alert> : null}
      {q && results.loading && !data ? <p role="status">{t("common.loading")}</p> : null}

      {data && data.total > 0 ? (
        <>
          <p className="muted" aria-live="polite">
            {t("search.results_for", { total: tp("common.results", data.total), q: data.query })} · {t("search.took", { ms: data.took_ms })}
          </p>
          <ol className="results">
            {data.items.map((h) => (
              <li key={`${h.document_id}-${h.page_number}`} className="result">
                <h2 className="result-title">
                  <Link to={h.url}>{h.filename}</Link>
                  <span className="result-page">{t("search.page_label", { page: h.page_number })}</span>
                </h2>
                <p className="snippet"><Marked text={h.snippet} /></p>
                <p className="result-meta muted">
                  {h.mime_type === "application/pdf" ? t("type.pdf") : t("type.image")} · {formatDate(h.created_at, false)}
                  {h.folder ? ` · ${t("search.in_folder", { folder: h.folder })}` : ""}
                </p>
                <Link className="btn" to={h.url}>{t("search.open_at_page", { page: h.page_number })}</Link>
              </li>
            ))}
          </ol>
          <Pagination page={data.page} pages={data.pages} onChange={(p) => update({ page: String(p) })} />
        </>
      ) : null}

      {data && data.total === 0 ? (
        <section className="empty" aria-live="polite">
          <h2>{t("search.empty_title", { q: data.query })}</h2>
          <p>{t("search.empty_tips")}</p>
          <ul>
            {(["search.tip1", "search.tip2", "search.tip3", "search.tip4"] as MessageKey[]).map((k) => <li key={k}>{t(k)}</li>)}
          </ul>
        </section>
      ) : null}
    </>
  );
}
