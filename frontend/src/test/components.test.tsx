import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Marked } from "../components/Marked";
import { I18nProvider } from "../i18n";
import { validateFile } from "../pages/Upload";
import { fr } from "../i18n";

describe("Marked (surlignage sans HTML)", () => {
  it("transforme les marqueurs en <mark> et échappe tout le reste", () => {
    const { container } = render(<p><Marked text={'avant \u0002<img src=x onerror=alert(1)>\u0003 après <b>gras</b>'} /></p>);
    expect(container.querySelectorAll("mark")).toHaveLength(1);
    expect(container.querySelector("mark")?.textContent).toBe("<img src=x onerror=alert(1)>");
    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("b")).toBeNull();
    expect(container.textContent).toContain("<b>gras</b>");
  });
  it("gère plusieurs passages surlignés", () => {
    const { container } = render(<p><Marked text={"\u0002un\u0003 deux \u0002trois\u0003"} /></p>);
    expect([...container.querySelectorAll("mark")].map((m) => m.textContent)).toEqual(["un", "trois"]);
  });
});

describe("validation des fichiers à l'import", () => {
  const t = (k: keyof typeof fr, p?: Record<string, string | number>) => `${k}:${JSON.stringify(p ?? {})}`;
  const file = (name: string, size: number) => new File([new Uint8Array(size)], name);
  it("accepte PDF et images, refuse les autres formats", () => {
    expect(validateFile(file("a.pdf", 10), 25, t)).toBeNull();
    expect(validateFile(file("B.JPG", 10), 25, t)).toBeNull();
    expect(validateFile(file("c.exe", 10), 25, t)).toContain("upload.err_type");
  });
  it("refuse les fichiers vides ou trop volumineux", () => {
    expect(validateFile(file("a.pdf", 0), 25, t)).toContain("upload.err_empty");
    expect(validateFile(file("a.pdf", 2 * 1024 * 1024), 1, t)).toContain('"max":1');
  });
});

import { StatusBadge } from "../components/StatusBadge";
describe("StatusBadge", () => {
  it("affiche un libellé textuel (pas seulement une couleur), traduit", () => {
    localStorage.setItem("docuscan.lang", "en");
    render(<I18nProvider><StatusBadge doc={{ status: "completed", warnings: 2, pages_done: 3, page_count: 3 }} /></I18nProvider>);
    expect(screen.getByText("Completed, 2 warnings")).toBeInTheDocument();
  });
});
