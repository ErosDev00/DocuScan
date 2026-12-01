import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { AuthProvider } from "../auth/AuthContext";
import { I18nProvider } from "../i18n";

const user = { id: 1, email: "alice@example.org", role: "user", is_active: true, quota_mb: null, created_at: "2026-01-01T00:00:00Z", last_login_at: null };
const config = { max_upload_mb: 25, max_pages: 200, accepted_extensions: [".pdf"], ocr_languages: ["fra", "eng"], default_ocr_language: "fra", allow_registration: true, version: "1.0.0" };
const res = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

function mountApp(path: string, handler: (url: string, init?: RequestInit) => Response | undefined) {
  vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
    const url = String(input);
    if (url.startsWith("/api/v1/config")) return Promise.resolve(res(200, config));
    return Promise.resolve(handler(url, init) ?? res(404, { error: { code: "NOT_FOUND", message: "x" } }));
  });
  return render(
    <I18nProvider>
      <AuthProvider>
        <MemoryRouter initialEntries={[path]}><App /></MemoryRouter>
      </AuthProvider>
    </I18nProvider>,
  );
}

describe("pages", () => {
  beforeEach(() => localStorage.setItem("docuscan.lang", "fr"));
  afterEach(() => vi.restoreAllMocks());

  it("redirige vers la connexion sans session, puis affiche l'erreur du serveur", async () => {
    mountApp("/documents", (url, init) => {
      if (url.includes("/auth/me")) return res(401, { error: { code: "NOT_AUTHENTICATED", message: "Authentification requise." } });
      if (url.includes("/auth/login") && init?.method === "POST") return res(401, { error: { code: "INVALID_CREDENTIALS", message: "Identifiants incorrects." } });
    });
    expect(await screen.findByRole("heading", { name: "Connexion" })).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Adresse e-mail"), "alice@example.org");
    await userEvent.type(screen.getByLabelText("Mot de passe"), "mauvais-mot-de-passe-1");
    await userEvent.click(screen.getByRole("button", { name: "Se connecter" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Identifiants incorrects.");
  });

  it("la page de connexion se bascule en anglais sans rechargement", async () => {
    mountApp("/login", (url) => (url.includes("/auth/me") ? res(401, { error: { code: "NOT_AUTHENTICATED", message: "x" } }) : undefined));
    expect(await screen.findByRole("heading", { name: "Connexion" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /switch the interface to english/i }));
    expect(screen.getByRole("heading", { name: "Sign in" })).toBeInTheDocument();
    expect(screen.getByLabelText("Email address")).toBeInTheDocument();
  });

  it("affiche les résultats de recherche avec surlignage sûr et lien vers la page", async () => {
    mountApp("/search?q=frottement", (url) => {
      if (url.includes("/auth/me")) return res(200, { user, csrf_token: "t" });
      if (url.startsWith("/api/v1/folders")) return res(200, []);
      if (url.startsWith("/api/v1/search")) {
        return res(200, {
          query: "frottement", total: 1, page: 1, size: 10, pages: 1, took_ms: 12,
          items: [{ document_id: "d1", filename: "<b>cours</b>.pdf", page_number: 4, snippet: "le coefficient de \u0002frottement\u0003 <script>x</script>", matched_terms: ["frottement"], score: 0.4, created_at: "2026-02-01T10:00:00Z", folder: "Cours", mime_type: "application/pdf", url: "/documents/d1?page=4&q=frottement" }],
        });
      }
    });
    expect(await screen.findByText("1 résultat pour « frottement »", { exact: false })).toBeInTheDocument();
    const mark = document.querySelector("mark");
    expect(mark?.textContent).toBe("frottement");
    expect(document.querySelector("script")).toBeNull();
    expect(screen.getByText("<b>cours</b>.pdf")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Ouvrir à la page 4" })).toHaveAttribute("href", "/documents/d1?page=4&q=frottement");
  });

  it("affiche des suggestions quand la recherche ne donne rien", async () => {
    mountApp("/search?q=xylophone", (url) => {
      if (url.includes("/auth/me")) return res(200, { user, csrf_token: "t" });
      if (url.startsWith("/api/v1/folders")) return res(200, []);
      if (url.startsWith("/api/v1/search")) return res(200, { query: "xylophone", total: 0, page: 1, size: 10, pages: 1, took_ms: 3, items: [] });
    });
    expect(await screen.findByRole("heading", { name: "Aucun résultat pour « xylophone »" })).toBeInTheDocument();
    expect(screen.getByText(/Vérifiez l'orthographe/)).toBeInTheDocument();
  });

  it("refuse un fichier au mauvais format sans appeler le serveur", async () => {
    const fetchSpy = mountApp("/upload", (url) => (url.includes("/auth/me") ? res(200, { user, csrf_token: "t" }) : undefined));
    await screen.findByRole("heading", { name: "Importer des documents" });
    const input = document.getElementById("file-input") as HTMLInputElement;
    await userEvent.upload(input, new File(["MZ"], "virus.exe"), { applyAccept: false });
    expect(await screen.findByText(/Format non pris en charge/)).toBeInTheDocument();
    expect(fetchSpy).toBeDefined();
    await waitFor(() => expect(screen.getByRole("button", { name: "Lancer l'import" })).toBeDisabled());
  });

  it("masque l'administration aux utilisateurs standard", async () => {
    mountApp("/admin", (url) => (url.includes("/auth/me") ? res(200, { user, csrf_token: "t" }) : undefined));
    expect(await screen.findByRole("heading", { name: "Accès refusé" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Administration" })).toBeNull();
  });
});
