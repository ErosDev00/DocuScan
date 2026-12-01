import { useState, type FormEvent } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { useI18n } from "../i18n";
import { LanguageSwitch } from "./LanguageSwitch";

export function Layout() {
  const { user, logout, config } = useAuth();
  const { t } = useI18n();
  const navigate = useNavigate();
  const [q, setQ] = useState("");

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const query = q.trim();
    if (query) navigate(`/search?q=${encodeURIComponent(query)}`);
  };

  return (
    <>
      <a href="#main" className="skip-link">
        {t("app.skip")}
      </a>
      <header className="app-header">
        <div className="header-row">
          <NavLink to="/" className="brand" aria-label={`${t("app.name")} — ${t("nav.dashboard")}`}>
            {t("app.name")}
          </NavLink>
          <form className="header-search" role="search" onSubmit={submit}>
            <label htmlFor="global-search" className="sr-only">
              {t("search.label")}
            </label>
            <input id="global-search" type="search" value={q} maxLength={200} placeholder={t("search.placeholder")} onChange={(e) => setQ(e.target.value)} />
            <button type="submit" className="btn btn-primary">
              {t("search.button")}
            </button>
          </form>
          <div className="header-tools">
            <LanguageSwitch />
            <span className="user-email" title={t("nav.signed_in_as", { email: user?.email ?? "" })}>
              {user?.email}
            </span>
            <button type="button" className="btn" onClick={() => void logout()}>
              {t("nav.logout")}
            </button>
          </div>
        </div>
        <nav className="main-nav" aria-label={t("nav.main")}>
          <NavLink to="/" end>
            {t("nav.dashboard")}
          </NavLink>
          <NavLink to="/upload">{t("nav.upload")}</NavLink>
          <NavLink to="/documents">{t("nav.library")}</NavLink>
          <NavLink to="/search">{t("nav.search")}</NavLink>
          {user?.role === "admin" ? <NavLink to="/admin">{t("nav.admin")}</NavLink> : null}
        </nav>
      </header>
      <main id="main" tabIndex={-1} className="app-main">
        <Outlet />
      </main>
      <footer className="app-footer">
        {t("app.name")} · {t("app.version", { version: config?.version ?? "" })}
      </footer>
    </>
  );
}
