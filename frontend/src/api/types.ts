export type DocStatus = "pending" | "processing" | "completed" | "failed";

export interface ErrorInfo {
  code: string;
  message: string;
}

export interface User {
  id: number;
  email: string;
  role: "user" | "admin";
  is_active: boolean;
  quota_mb: number | null;
  created_at: string;
  last_login_at: string | null;
}

export interface SessionInfo {
  user: User;
  csrf_token: string;
}

export interface PublicConfig {
  max_upload_mb: number;
  max_pages: number;
  accepted_extensions: string[];
  ocr_languages: string[];
  default_ocr_language: string;
  allow_registration: boolean;
  version: string;
}

export interface DocumentItem {
  id: string;
  filename: string;
  mime_type: string;
  size_bytes: number;
  sha256: string;
  status: DocStatus;
  language: string;
  folder: string | null;
  page_count: number | null;
  pages_done: number;
  warnings: number;
  error: ErrorInfo | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentList {
  items: DocumentItem[];
  total: number;
  page: number;
  size: number;
  pages: number;
}

export interface PageMeta {
  page_number: number;
  method: "native" | "ocr";
  ocr_confidence: number | null;
  warning: ErrorInfo | null;
  characters: number;
}

export interface PageContent {
  document_id: string;
  page_number: number;
  page_count: number | null;
  text: string;
  highlighted: string | null;
  method: "native" | "ocr";
  ocr_confidence: number | null;
  warning: ErrorInfo | null;
}

export interface SearchHit {
  document_id: string;
  filename: string;
  page_number: number;
  snippet: string;
  matched_terms: string[];
  score: number;
  created_at: string;
  folder: string | null;
  mime_type: string;
  url: string;
}

export interface SearchResponse {
  query: string;
  total: number;
  page: number;
  size: number;
  pages: number;
  took_ms: number;
  items: SearchHit[];
}

export interface MyStats {
  documents: { total: number; pending: number; processing: number; completed: number; failed: number };
  pages_indexed: number;
  storage: { used_bytes: number; quota_mb: number };
  recent_failures: { id: string; filename: string; updated_at: string; error: ErrorInfo | null }[];
}

export interface AdminStats {
  users: { total: number; active: number };
  documents: { total: number; pending: number; processing: number; completed: number; failed: number };
  pages_indexed: number;
  storage_bytes: number;
  queue_length: number | null;
  jobs_last_7_days: { completed: number; median_ms: number | null; p95_ms: number | null; failures_by_code: Record<string, number> };
  recent_failures: { job_id: number; document_id: string; attempts: number; finished_at: string | null; error_code: string | null; message: string | null }[];
}

export interface AdminUser {
  id: number;
  email: string;
  role: "user" | "admin";
  is_active: boolean;
  quota_mb: number | null;
  created_at: string;
  last_login_at: string | null;
  documents: number;
  storage_bytes: number;
}

export interface RuntimeSettings {
  max_upload_mb: number;
  max_pages: number;
  user_quota_mb: number;
  retention_days: number;
  ocr_languages: string[];
  default_ocr_language: string;
}

export interface AuditPage {
  total: number;
  page: number;
  size: number;
  pages: number;
  event_types: string[];
  items: { id: number; event_type: string; timestamp: string; actor: string | null; document_id: string | null; metadata: Record<string, unknown> }[];
}
