import { LANGS, useI18n } from "../i18n";

/** Bascule FR / EN : le choix est mémorisé et appliqué immédiatement, sans rechargement. */
export function LanguageSwitch() {
  const { lang, setLang, t } = useI18n();
  return (
    <div className="lang-switch" role="group" aria-label={t("lang.label")}>
      {LANGS.map((l) => (
        <button
          key={l}
          type="button"
          lang={l}
          className={l === lang ? "active" : ""}
          aria-pressed={l === lang}
          aria-label={t(l === "fr" ? "lang.switch_to_fr" : "lang.switch_to_en")}
          onClick={() => setLang(l)}
        >
          {l.toUpperCase()}
        </button>
      ))}
    </div>
  );
}
