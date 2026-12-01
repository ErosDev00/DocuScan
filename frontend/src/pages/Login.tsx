import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation } from "react-router-dom";
import { Alert } from "../components/Alert";
import { LanguageSwitch } from "../components/LanguageSwitch";
import { useAuth } from "../auth/AuthContext";
import { useI18n } from "../i18n";
import { errorText } from "../utils/errors";

export function AuthPage({ mode }: { mode: "login" | "register" }) {
  const { user, login, register, config, sessionExpired } = useAuth();
  const { t } = useI18n();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to={(location.state as { from?: string } | null)?.from ?? "/"} replace />;
  const isLogin = mode === "login";

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await (isLogin ? login(email.trim(), password) : register(email.trim(), password));
    } catch (err) {
      setError(errorText(err, t));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-lang">
        <LanguageSwitch />
      </div>
      <div className="auth-card">
        <h1>{t("app.name")}</h1>
        <p className="muted">{t("app.tagline")}</p>
        <h2>{t(isLogin ? "auth.login_title" : "auth.register_title")}</h2>
        {sessionExpired && isLogin ? <Alert kind="warning">{t("error.session_expired")}</Alert> : null}
        {error ? <Alert>{error}</Alert> : null}
        <form onSubmit={submit} noValidate>
          <label htmlFor="email">{t("auth.email")}</label>
          <input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
          <label htmlFor="password">{t("auth.password")}</label>
          <input
            id="password"
            type="password"
            autoComplete={isLogin ? "current-password" : "new-password"}
            required
            value={password}
            aria-describedby={isLogin ? undefined : "pw-hint"}
            onChange={(e) => setPassword(e.target.value)}
          />
          {!isLogin ? (
            <p id="pw-hint" className="hint">
              {t("auth.password_hint")}
            </p>
          ) : null}
          <button type="submit" className="btn btn-primary btn-block" disabled={busy || !email || !password}>
            {busy ? t("auth.working") : t(isLogin ? "auth.submit_login" : "auth.submit_register")}
          </button>
        </form>
        {config?.allow_registration !== false || !isLogin ? (
          <p className="auth-switch">
            {isLogin ? (
              <>
                {t("auth.no_account")} <Link to="/register">{t("auth.create_link")}</Link>
              </>
            ) : (
              <>
                {t("auth.have_account")} <Link to="/login">{t("auth.login_link")}</Link>
              </>
            )}
          </p>
        ) : null}
      </div>
    </div>
  );
}
