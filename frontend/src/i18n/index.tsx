import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { setApiLanguage } from "../api/client";
import { en } from "./en";
import { fr, type MessageKey } from "./fr";

export type Lang = "fr" | "en";
export const LANGS: Lang[] = ["fr", "en"];
const STORAGE_KEY = "docuscan.lang";
const DICTS: Record<Lang, Record<string, string>> = { fr, en };

export function detectInitialLang(): Lang {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved === "fr" || saved === "en") return saved;
  } catch {
    /* stockage indisponible : on retombe sur la langue du navigateur */
  }
  return (navigator.language || "fr").toLowerCase().startsWith("en") ? "en" : "fr";
}

export function interpolate(template: string, params?: Record<string, string | number>): string {
  if (!params) return template;
  return template.replace(/\{(\w+)\}/g, (_, k: string) => (k in params ? String(params[k]) : `{${k}}`));
}

interface I18nValue {
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: (key: MessageKey, params?: Record<string, string | number>) => string;
  /** Pluriel : base = clé sans suffixe (ex. "common.results" -> common.results_one / _other). */
  tp: (base: string, count: number, params?: Record<string, string | number>) => string;
  has: (key: string) => boolean;
  formatDate: (value: string | Date | null | undefined, withTime?: boolean) => string;
  formatNumber: (value: number) => string;
  formatBytes: (bytes: number) => string;
}

const I18nContext = createContext<I18nValue | null>(null);

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(detectInitialLang);

  useEffect(() => {
    setApiLanguage(lang);
    document.documentElement.lang = lang;
    document.title = `${DICTS[lang]["app.name"]} — ${DICTS[lang]["app.tagline"]}`;
  }, [lang]);

  const setLang = useCallback((next: Lang) => {
    setLangState(next);
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {
      /* préférence non mémorisée */
    }
  }, []);

  const value = useMemo<I18nValue>(() => {
    const dict = DICTS[lang];
    const t: I18nValue["t"] = (key, params) => interpolate(dict[key] ?? fr[key] ?? key, params);
    const rules = new Intl.PluralRules(lang);
    return {
      lang,
      setLang,
      t,
      tp: (base, count, params) => {
        const form = rules.select(count) === "one" ? "one" : "other";
        const tpl = dict[`${base}_${form}`] ?? dict[`${base}_other`] ?? base;
        return interpolate(tpl, { count, ...params });
      },
      has: (key) => key in dict,
      formatDate: (value, withTime = true) => {
        if (!value) return "—";
        const d = typeof value === "string" ? new Date(value) : value;
        if (Number.isNaN(d.getTime())) return "—";
        return new Intl.DateTimeFormat(lang, withTime ? { dateStyle: "medium", timeStyle: "short" } : { dateStyle: "medium" }).format(d);
      },
      formatNumber: (n) => new Intl.NumberFormat(lang).format(n),
      formatBytes: (bytes) => {
        const units = [t("unit.b"), t("unit.kb"), t("unit.mb"), t("unit.gb")];
        let v = bytes;
        let i = 0;
        while (v >= 1024 && i < units.length - 1) {
          v /= 1024;
          i += 1;
        }
        const digits = i === 0 || v >= 100 ? 0 : 1;
        return `${new Intl.NumberFormat(lang, { maximumFractionDigits: digits }).format(v)} ${units[i]}`;
      },
    };
  }, [lang, setLang]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18nValue {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n doit être utilisé dans <I18nProvider>");
  return ctx;
}

export { fr, en };
export type { MessageKey };
