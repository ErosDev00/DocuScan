import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api, ApiError, buildQuery, setApiLanguage, setUnauthorizedHandler } from "../api/client";

const json = (status: number, body: unknown) =>
  Promise.resolve(new Response(status === 204 ? null : JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));

describe("client API", () => {
  beforeEach(() => {
    document.cookie = "docuscan_csrf=tok123; path=/";
    setApiLanguage("fr");
  });
  afterEach(() => {
    vi.restoreAllMocks();
    setUnauthorizedHandler(null);
    document.cookie = "docuscan_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/";
  });

  it("envoie la langue courante et le jeton CSRF sur les requêtes modifiantes uniquement", async () => {
    const spy = vi.spyOn(globalThis, "fetch").mockImplementation(() => json(200, {}));
    setApiLanguage("en");
    await api("/documents");
    await api("/documents/1", { method: "DELETE" });
    const [, getInit] = spy.mock.calls[0];
    const [, delInit] = spy.mock.calls[1];
    expect((getInit!.headers as Record<string, string>)["Accept-Language"]).toBe("en");
    expect((getInit!.headers as Record<string, string>)["X-CSRF-Token"]).toBeUndefined();
    expect((delInit!.headers as Record<string, string>)["X-CSRF-Token"]).toBe("tok123");
  });

  it("transforme les erreurs du serveur en ApiError avec code, message et identifiant de requête", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(() => json(413, { error: { code: "FILE_TOO_LARGE", message: "Fichier trop volumineux", correlation_id: "abc" } }));
    await expect(api("/x")).rejects.toMatchObject({ status: 413, code: "FILE_TOO_LARGE", message: "Fichier trop volumineux", correlationId: "abc" });
  });

  it("déclenche le gestionnaire de session expirée sur 401 (sauf si demandé autrement)", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    vi.spyOn(globalThis, "fetch").mockImplementation(() => json(401, { error: { code: "SESSION_EXPIRED", message: "x" } }));
    await expect(api("/documents")).rejects.toBeInstanceOf(ApiError);
    expect(handler).toHaveBeenCalledTimes(1);
    await expect(api("/auth/me", { skipAuthRedirect: true })).rejects.toBeInstanceOf(ApiError);
    expect(handler).toHaveBeenCalledTimes(1);
  });

  it("signale une panne réseau par un code dédié", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("Failed to fetch"));
    await expect(api("/documents")).rejects.toMatchObject({ code: "NETWORK", status: 0 });
  });

  it("construit la query string sans valeurs vides", () => {
    expect(buildQuery({ q: "énergie cinétique", page: 2, type: "", folder: undefined })).toBe("?q=%C3%A9nergie+cin%C3%A9tique&page=2");
  });
});
