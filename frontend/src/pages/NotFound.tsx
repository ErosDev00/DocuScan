import { Link } from "react-router-dom";
import { useI18n } from "../i18n";

export function NotFound({ forbidden = false }: { forbidden?: boolean }) {
  const { t } = useI18n();
  return (
    <section className="empty">
      <h1>{t(forbidden ? "forbidden.title" : "notfound.title")}</h1>
      <p>{t(forbidden ? "forbidden.text" : "notfound.text")}</p>
      <Link className="btn btn-primary" to="/">{t("notfound.home")}</Link>
    </section>
  );
}
