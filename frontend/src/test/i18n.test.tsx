import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { LanguageSwitch } from "../components/LanguageSwitch";
import { en, fr, I18nProvider, interpolate, useI18n } from "../i18n";

const placeholders = (s: string) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();

describe("dictionnaires FR / EN", () => {
  it("contiennent exactement les mêmes clés", () => {
    expect(Object.keys(en).sort()).toEqual(Object.keys(fr).sort());
  });
  it("utilisent les mêmes paramètres {…} dans chaque traduction", () => {
    for (const key of Object.keys(fr) as (keyof typeof fr)[]) {
      expect(placeholders(en[key]), key).toEqual(placeholders(fr[key]));
    }
  });
  it("n'ont aucune traduction vide", () => {
    for (const key of Object.keys(fr) as (keyof typeof fr)[]) {
      expect(fr[key].trim(), `fr:${key}`).not.toBe("");
      expect(en[key].trim(), `en:${key}`).not.toBe("");
    }
  });
});

describe("interpolation et pluriels", () => {
  it("remplace les paramètres et laisse les inconnus visibles", () => {
    expect(interpolate("Bonjour {name}", { name: "Awa" })).toBe("Bonjour Awa");
    expect(interpolate("Bonjour {name}", {})).toBe("Bonjour {name}");
  });
});

function Probe() {
  const { t, tp, formatBytes } = useI18n();
  return (
    <div>
      <h1>{t("nav.library")}</h1>
      <p data-testid="plural">{tp("common.results", 1)} / {tp("common.results", 5)}</p>
      <p data-testid="bytes">{formatBytes(25 * 1024 * 1024)}</p>
      <LanguageSwitch />
    </div>
  );
}

describe("bascule de langue", () => {
  it("change l'interface immédiatement, mémorise le choix et met à jour <html lang>", () => {
    localStorage.setItem("docuscan.lang", "fr");
    render(<I18nProvider><Probe /></I18nProvider>);
    expect(screen.getByRole("heading", { name: "Bibliothèque" })).toBeInTheDocument();
    expect(screen.getByTestId("plural")).toHaveTextContent("1 résultat / 5 résultats");
    expect(screen.getByTestId("bytes")).toHaveTextContent("25 Mo");
    expect(document.documentElement.lang).toBe("fr");

    fireEvent.click(screen.getByRole("button", { name: /switch the interface to english/i }));
    expect(screen.getByRole("heading", { name: "Library" })).toBeInTheDocument();
    expect(screen.getByTestId("plural")).toHaveTextContent("1 result / 5 results");
    expect(screen.getByTestId("bytes")).toHaveTextContent("25 MB");
    expect(document.documentElement.lang).toBe("en");
    expect(localStorage.getItem("docuscan.lang")).toBe("en");

    fireEvent.click(screen.getByRole("button", { name: /passer l'interface en français/i }));
    expect(screen.getByRole("heading", { name: "Bibliothèque" })).toBeInTheDocument();
  });

  it("expose l'état courant aux technologies d'assistance (aria-pressed)", () => {
    localStorage.setItem("docuscan.lang", "en");
    render(<I18nProvider><LanguageSwitch /></I18nProvider>);
    expect(screen.getByRole("button", { name: /switch the interface to english/i })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: /passer l'interface en français/i })).toHaveAttribute("aria-pressed", "false");
  });

  it("choisit l'anglais par défaut si le navigateur est en anglais et qu'aucun choix n'est mémorisé", () => {
    Object.defineProperty(navigator, "language", { value: "en-GB", configurable: true });
    render(<I18nProvider><Probe /></I18nProvider>);
    expect(screen.getByRole("heading", { name: "Library" })).toBeInTheDocument();
    Object.defineProperty(navigator, "language", { value: "fr-FR", configurable: true });
  });
});
