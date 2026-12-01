import { useEffect, useState, type FormEvent } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { api } from "../api/client";
import type { AdminStats, AdminUser, AuditPage, RuntimeSettings } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { Alert } from "../components/Alert";
import { Pagination } from "../components/Pagination";
import { useI18n, type MessageKey } from "../i18n";
import { errorText } from "../utils/errors";
import { useAsync } from "../utils/useAsync";

export function AdminLayout() {
  const { t } = useI18n();
  return (
    <>
      <h1>{t("admin.title")}</h1>
      <p className="hint">{t("admin.privacy_note")}</p>
      <nav className="sub-nav" aria-label={t("admin.nav")}>
        <NavLink to="/admin" end>{t("admin.tab.overview")}</NavLink>
        <NavLink to="/admin/users">{t("admin.tab.users")}</NavLink>
        <NavLink to="/admin/settings">{t("admin.tab.settings")}</NavLink>
        <NavLink to="/admin/audit">{t("admin.tab.audit")}</NavLink>
      </nav>
      <Outlet />
    </>
  );
}

const ms = (v: number | null) => (v === null ? "—" : v >= 1000 ? `${(v / 1000).toFixed(1)} s` : `${v} ms`);

export function AdminOverview() {
  const { t, formatBytes, formatNumber, formatDate } = useI18n();
  const stats = useAsync((signal) => api<AdminStats>("/admin/stats", { signal }), [], 10000);
  const s = stats.data;
  if (stats.error) return <Alert>{errorText(stats.error, t)}</Alert>;
  if (!s) return <p role="status">{t("common.loading")}</p>;
  const codes = Object.entries(s.jobs_last_7_days.failures_by_code);
  return (
    <>
      <div className="cards">
        <div className="card"><span className="card-label">{t("admin.stat.users")}</span><span className="card-value">{s.users.active} / {s.users.total}</span></div>
        <div className="card"><span className="card-label">{t("admin.stat.documents")}</span><span className="card-value">{formatNumber(s.documents.total)}</span></div>
        <div className="card"><span className="card-label">{t("admin.stat.pages")}</span><span className="card-value">{formatNumber(s.pages_indexed)}</span></div>
        <div className="card"><span className="card-label">{t("admin.stat.storage")}</span><span className="card-value small">{formatBytes(s.storage_bytes)}</span></div>
        <div className="card"><span className="card-label">{t("admin.stat.queue")}</span><span className="card-value">{s.queue_length ?? t("admin.stat.queue_unknown")}</span></div>
      </div>
      <h2>{t("admin.stat.jobs")}</h2>
      <p>{t("admin.stat.jobs_summary", { completed: s.jobs_last_7_days.completed, median: ms(s.jobs_last_7_days.median_ms), p95: ms(s.jobs_last_7_days.p95_ms) })}</p>
      <h2>{t("admin.stat.failures_by_code")}</h2>
      {codes.length ? (
        <ul className="plain-list">{codes.map(([c, n]) => <li key={c}><code>{c}</code> : {n}</li>)}</ul>
      ) : <p className="muted">{t("admin.stat.none")}</p>}
      <h2>{t("admin.stat.recent_failures")}</h2>
      {s.recent_failures.length ? (
        <div className="table-wrap">
          <table className="table">
            <thead><tr><th scope="col">{t("admin.col.job")}</th><th scope="col">{t("admin.col.document")}</th><th scope="col">{t("admin.col.attempts")}</th><th scope="col">{t("admin.col.error")}</th><th scope="col">{t("admin.col.when")}</th></tr></thead>
            <tbody>
              {s.recent_failures.map((f) => (
                <tr key={f.job_id}>
                  <td data-label={t("admin.col.job")}>#{f.job_id}</td>
                  <td data-label={t("admin.col.document")} className="mono">{f.document_id.slice(0, 8)}</td>
                  <td data-label={t("admin.col.attempts")}>{f.attempts}</td>
                  <td data-label={t("admin.col.error")}><code>{f.error_code}</code> {f.message}</td>
                  <td data-label={t("admin.col.when")}>{formatDate(f.finished_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : <p className="muted">{t("admin.stat.none")}</p>}
    </>
  );
}

export function AdminUsers() {
  const { t, formatBytes, formatDate } = useI18n();
  const { user: me } = useAuth();
  const users = useAsync((signal) => api<AdminUser[]>("/admin/users", { signal }), []);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const patch = async (u: AdminUser, body: Record<string, unknown>) => {
    try {
      await api(`/admin/users/${u.id}`, { method: "PATCH", body });
      setError(null);
      setNotice(t("common.saved"));
      users.reload();
    } catch (e) {
      setNotice(null);
      setError(errorText(e, t));
    }
  };

  if (users.error) return <Alert>{errorText(users.error, t)}</Alert>;
  if (!users.data) return <p role="status">{t("common.loading")}</p>;
  return (
    <>
      {error ? <Alert>{error}</Alert> : null}
      {notice ? <Alert kind="success">{notice}</Alert> : null}
      <div className="table-wrap">
        <table className="table">
          <caption className="sr-only">{t("admin.tab.users")}</caption>
          <thead>
            <tr>
              <th scope="col">{t("admin.users.email")}</th><th scope="col">{t("admin.users.role")}</th><th scope="col">{t("admin.users.status")}</th>
              <th scope="col">{t("admin.users.docs")}</th><th scope="col">{t("admin.users.storage")}</th><th scope="col">{t("admin.users.quota")}</th>
              <th scope="col">{t("admin.users.last_login")}</th><th scope="col">{t("lib.col.actions")}</th>
            </tr>
          </thead>
          <tbody>
            {users.data.map((u) => {
              const self = u.id === me?.id;
              return (
                <tr key={u.id}>
                  <td data-label={t("admin.users.email")}>{u.email} {self ? <span className="muted">{t("admin.users.self")}</span> : null}</td>
                  <td data-label={t("admin.users.role")}>
                    <label className="sr-only" htmlFor={`role-${u.id}`}>{t("admin.users.role")} {u.email}</label>
                    <select id={`role-${u.id}`} value={u.role} disabled={self} onChange={(e) => void patch(u, { role: e.target.value })}>
                      <option value="user">{t("admin.users.role_user")}</option>
                      <option value="admin">{t("admin.users.role_admin")}</option>
                    </select>
                  </td>
                  <td data-label={t("admin.users.status")}><span className={`badge ${u.is_active ? "badge-completed" : "badge-failed"}`}>{u.is_active ? t("admin.users.active") : t("admin.users.disabled")}</span></td>
                  <td data-label={t("admin.users.docs")}>{u.documents}</td>
                  <td data-label={t("admin.users.storage")}>{formatBytes(u.storage_bytes)}</td>
                  <td data-label={t("admin.users.quota")}>
                    <QuotaEditor user={u} onSave={(quota) => patch(u, quota === null ? { clear_quota: true } : { quota_mb: quota })} />
                  </td>
                  <td data-label={t("admin.users.last_login")}>{u.last_login_at ? formatDate(u.last_login_at) : t("admin.users.never")}</td>
                  <td data-label={t("lib.col.actions")}>
                    <button type="button" className={`btn${u.is_active ? " btn-danger" : ""}`} disabled={self} onClick={() => void patch(u, { is_active: !u.is_active })}>
                      {u.is_active ? t("admin.users.deactivate") : t("admin.users.activate")}
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}

function QuotaEditor({ user, onSave }: { user: AdminUser; onSave: (q: number | null) => void }) {
  const { t } = useI18n();
  const [value, setValue] = useState(user.quota_mb?.toString() ?? "");
  useEffect(() => setValue(user.quota_mb?.toString() ?? ""), [user.quota_mb]);
  return (
    <form className="inline-form" onSubmit={(e) => { e.preventDefault(); onSave(value.trim() === "" ? null : Number(value)); }}>
      <label className="sr-only" htmlFor={`quota-${user.id}`}>{t("admin.users.set_quota", { email: user.email })}</label>
      <input id={`quota-${user.id}`} type="number" min={1} max={100000} value={value} placeholder={t("admin.users.quota_default")} onChange={(e) => setValue(e.target.value)} className="narrow" />
      <button type="submit" className="btn">{t("common.save")}</button>
    </form>
  );
}

export function AdminSettings() {
  const { t, has } = useI18n();
  const { refreshConfig } = useAuth();
  const settings = useAsync((signal) => api<RuntimeSettings>("/admin/settings", { signal }), []);
  const cfg = useAsync((signal) => api<{ ocr_languages: string[] }>("/config", { signal }), []);
  const [form, setForm] = useState<RuntimeSettings | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  useEffect(() => { if (settings.data) setForm(settings.data); }, [settings.data]);

  if (settings.error) return <Alert>{errorText(settings.error, t)}</Alert>;
  if (!form) return <p role="status">{t("common.loading")}</p>;

  const num = (k: "max_upload_mb" | "max_pages" | "user_quota_mb" | "retention_days") => (
    <div key={k}>
      <label htmlFor={`s-${k}`}>{t(`admin.settings.${k}` as MessageKey)}</label>
      <input id={`s-${k}`} type="number" min={k === "retention_days" ? 0 : 1} value={form[k]} onChange={(e) => setForm({ ...form, [k]: Number(e.target.value) })} />
    </div>
  );
  const available = Array.from(new Set([...(cfg.data?.ocr_languages ?? []), ...form.ocr_languages]));
  const toggle = (l: string) => setForm({ ...form, ocr_languages: form.ocr_languages.includes(l) ? form.ocr_languages.filter((x) => x !== l) : [...form.ocr_languages, l] });
  const label = (l: string) => (has(`ocrlang.${l}`) ? t(`ocrlang.${l}` as MessageKey) : l);

  const save = async (e: FormEvent) => {
    e.preventDefault();
    try {
      const updated = await api<RuntimeSettings>("/admin/settings", { method: "PATCH", body: form });
      setForm(updated);
      setError(null);
      setNotice(t("common.saved"));
      void refreshConfig();
    } catch (err) {
      setNotice(null);
      setError(errorText(err, t));
    }
  };

  return (
    <form onSubmit={save} className="settings-form">
      <h2>{t("admin.settings.title")}</h2>
      {error ? <Alert>{error}</Alert> : null}
      {notice ? <Alert kind="success">{notice}</Alert> : null}
      <div className="filters">{(["max_upload_mb", "max_pages", "user_quota_mb", "retention_days"] as const).map(num)}</div>
      <fieldset>
        <legend>{t("admin.settings.ocr_languages")}</legend>
        {available.map((l) => (
          <label key={l} className="checkbox"><input type="checkbox" checked={form.ocr_languages.includes(l)} onChange={() => toggle(l)} /> {label(l)} ({l})</label>
        ))}
      </fieldset>
      <label htmlFor="s-default-lang">{t("admin.settings.default_ocr_language")}</label>
      <select id="s-default-lang" value={form.default_ocr_language} onChange={(e) => setForm({ ...form, default_ocr_language: e.target.value })}>
        {form.ocr_languages.map((l) => <option key={l} value={l}>{label(l)} ({l})</option>)}
      </select>
      <p className="hint">{t("admin.settings.note")}</p>
      <button type="submit" className="btn btn-primary">{t("common.save")}</button>
    </form>
  );
}

export function AdminAudit() {
  const { t, formatDate } = useI18n();
  const [page, setPage] = useState(1);
  const [type, setType] = useState("");
  const audit = useAsync((signal) => api<AuditPage>("/admin/audit", { query: { page, event_type: type, size: 20 }, signal }), [page, type]);
  const d = audit.data;
  if (audit.error) return <Alert>{errorText(audit.error, t)}</Alert>;
  if (!d) return <p role="status">{t("common.loading")}</p>;
  return (
    <>
      <h2>{t("admin.audit.title")}</h2>
      <div className="filters">
        <div>
          <label htmlFor="a-type">{t("admin.audit.filter")}</label>
          <select id="a-type" value={type} onChange={(e) => { setType(e.target.value); setPage(1); }}>
            <option value="">{t("common.all")}</option>
            {d.event_types.map((e) => <option key={e} value={e}>{e}</option>)}
          </select>
        </div>
      </div>
      <div className="table-wrap">
        <table className="table">
          <thead><tr><th scope="col">{t("admin.col.when")}</th><th scope="col">{t("admin.audit.event")}</th><th scope="col">{t("admin.audit.actor")}</th><th scope="col">{t("admin.audit.details")}</th></tr></thead>
          <tbody>
            {d.items.map((e) => (
              <tr key={e.id}>
                <td data-label={t("admin.col.when")}>{formatDate(e.timestamp)}</td>
                <td data-label={t("admin.audit.event")}><code>{e.event_type}</code></td>
                <td data-label={t("admin.audit.actor")}>{e.actor ?? t("admin.audit.system")}</td>
                <td data-label={t("admin.audit.details")} className="mono small">{e.document_id ? `doc:${e.document_id.slice(0, 8)} ` : ""}{Object.keys(e.metadata).length ? JSON.stringify(e.metadata) : ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Pagination page={d.page} pages={d.pages} onChange={setPage} />
    </>
  );
}
