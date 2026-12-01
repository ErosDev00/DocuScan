import type { DocumentItem } from "./types";

const BASE = "/api/v1";
let currentLang = "fr";
let onUnauthorized: (() => void) | null = null;

export function setApiLanguage(lang: string): void {
  currentLang = lang;
}
export function setUnauthorizedHandler(fn: (() => void) | null): void {
  onUnauthorized = fn;
}

export class ApiError extends Error {
  status: number;
  code: string;
  correlationId?: string;
  details?: Record<string, unknown>;
  constructor(status: number, code: string, message: string, correlationId?: string, details?: Record<string, unknown>) {
    super(message);
    this.status = status;
    this.code = code;
    this.correlationId = correlationId;
    this.details = details;
  }
}

export function readCsrfCookie(): string {
  const match = document.cookie.split("; ").find((c) => c.startsWith("docuscan_csrf="));
  return match ? decodeURIComponent(match.split("=")[1]) : "";
}

type Query = Record<string, string | number | boolean | undefined | null>;

export function buildQuery(query?: Query): string {
  if (!query) return "";
  const params = new URLSearchParams();
  for (const [k, v] of Object.entries(query)) {
    if (v !== undefined && v !== null && v !== "") params.set(k, String(v));
  }
  const s = params.toString();
  return s ? `?${s}` : "";
}

async function toApiError(res: Response): Promise<ApiError> {
  try {
    const body = await res.json();
    const e = body?.error;
    if (e) return new ApiError(res.status, e.code ?? "ERROR", e.message ?? "", e.correlation_id, e.details);
  } catch {
    /* corps non JSON */
  }
  return new ApiError(res.status, "HTTP_" + res.status, "");
}

export async function api<T>(
  path: string,
  opts: { method?: string; body?: unknown; query?: Query; signal?: AbortSignal; skipAuthRedirect?: boolean } = {},
): Promise<T> {
  const method = opts.method ?? "GET";
  const headers: Record<string, string> = { "Accept-Language": currentLang, Accept: "application/json" };
  if (method !== "GET" && method !== "HEAD") headers["X-CSRF-Token"] = readCsrfCookie();
  let body: BodyInit | undefined;
  if (opts.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(opts.body);
  }
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}${buildQuery(opts.query)}`, { method, headers, body, credentials: "same-origin", signal: opts.signal });
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new ApiError(0, "NETWORK", "");
  }
  if (!res.ok) {
    const err = await toApiError(res);
    if (res.status === 401 && !opts.skipAuthRedirect) onUnauthorized?.();
    throw err;
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

/** Envoi d'un fichier avec progression (fetch ne sait pas suivre l'envoi, XMLHttpRequest oui). */
export function uploadDocument(
  file: File,
  opts: { language?: string; folder?: string; onProgress?: (percent: number) => void; signal?: AbortSignal },
): Promise<DocumentItem> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${BASE}/documents`);
    xhr.setRequestHeader("Accept-Language", currentLang);
    xhr.setRequestHeader("X-CSRF-Token", readCsrfCookie());
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) opts.onProgress?.(Math.round((e.loaded * 100) / e.total));
    };
    xhr.onerror = () => reject(new ApiError(0, "NETWORK", ""));
    xhr.onabort = () => reject(new DOMException("Aborted", "AbortError"));
    xhr.onload = () => {
      let parsed: any = null;
      try {
        parsed = JSON.parse(xhr.responseText);
      } catch {
        /* réponse non JSON */
      }
      if (xhr.status >= 200 && xhr.status < 300) return resolve(parsed as DocumentItem);
      if (xhr.status === 401) onUnauthorized?.();
      const e = parsed?.error;
      reject(new ApiError(xhr.status, e?.code ?? "HTTP_" + xhr.status, e?.message ?? "", e?.correlation_id, e?.details));
    };
    opts.signal?.addEventListener("abort", () => xhr.abort());
    const form = new FormData();
    form.append("file", file);
    if (opts.language) form.append("language", opts.language);
    if (opts.folder) form.append("folder", opts.folder);
    xhr.send(form);
  });
}

export const fileUrl = (id: string, download = false) => `${BASE}/documents/${id}/file${download ? "?download=true" : ""}`;
