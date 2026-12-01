import { useCallback, useEffect, useRef, useState, type ChangeEvent, type DragEvent } from "react";
import { Link } from "react-router-dom";
import { ApiError, uploadDocument } from "../api/client";
import type { DocumentItem } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { Alert } from "../components/Alert";
import { useI18n, type MessageKey } from "../i18n";
import { errorText } from "../utils/errors";

type ItemStatus = "queued" | "uploading" | "done" | "error";
interface Item {
  id: number;
  file: File;
  status: ItemStatus;
  percent: number;
  error?: string;
  doc?: DocumentItem;
}

const EXTENSIONS = [".pdf", ".png", ".jpg", ".jpeg"];
let nextId = 1;

export function validateFile(file: File, maxMb: number, t: (k: MessageKey, p?: Record<string, string | number>) => string): string | null {
  const name = file.name.toLowerCase();
  if (!EXTENSIONS.some((e) => name.endsWith(e))) return t("upload.err_type");
  if (file.size === 0) return t("upload.err_empty");
  if (file.size > maxMb * 1024 * 1024) return t("upload.err_size", { max: maxMb });
  return null;
}

export function UploadPage() {
  const { config } = useAuth();
  const { t, has, formatBytes } = useI18n();
  const maxMb = config?.max_upload_mb ?? 25;
  const languages = config?.ocr_languages?.length ? config.ocr_languages : ["fra", "eng"];
  const [items, setItems] = useState<Item[]>([]);
  const [language, setLanguage] = useState(config?.default_ocr_language ?? "fra");
  const [folder, setFolder] = useState("");
  const [dragging, setDragging] = useState(false);
  const [announce, setAnnounce] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const running = useRef(false);
  const itemsRef = useRef<Item[]>([]);
  itemsRef.current = items;

  useEffect(() => {
    if (config?.default_ocr_language) setLanguage(config.default_ocr_language);
  }, [config?.default_ocr_language]);

  const patch = useCallback((id: number, change: Partial<Item>) => setItems((list) => list.map((i) => (i.id === id ? { ...i, ...change } : i))), []);

  const addFiles = (files: FileList | File[]) => {
    const added: Item[] = Array.from(files).map((file) => {
      const problem = validateFile(file, maxMb, t);
      return { id: nextId++, file, status: problem ? "error" : "queued", percent: 0, error: problem ?? undefined } as Item;
    });
    setItems((list) => [...list, ...added]);
  };

  const onPick = (e: ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) addFiles(e.target.files);
    e.target.value = "";
  };
  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setDragging(false);
    if (e.dataTransfer.files.length) addFiles(e.dataTransfer.files);
  };

  const start = async () => {
    if (running.current) return;
    running.current = true;
    try {
      // Envois séquentiels : prévisible pour l'utilisateur et doux pour le serveur.
      for (const queued of itemsRef.current.filter((i) => i.status === "queued")) {
        patch(queued.id, { status: "uploading", percent: 0 });
        setAnnounce(t("upload.progress", { name: queued.file.name, percent: 0 }));
        try {
          const doc = await uploadDocument(queued.file, {
            language,
            folder: folder.trim() || undefined,
            onProgress: (percent) => patch(queued.id, { percent }),
          });
          patch(queued.id, { status: "done", percent: 100, doc });
          setAnnounce(`${queued.file.name} — ${t("upload.status.done")}`);
        } catch (err) {
          const message = errorText(err, t);
          patch(queued.id, { status: "error", error: err instanceof ApiError && err.status === 0 ? t("error.network") : message });
          setAnnounce(`${queued.file.name} — ${message}`);
        }
      }
    } finally {
      running.current = false;
    }
  };

  const queuedCount = items.filter((i) => i.status === "queued").length;
  const anyDone = items.some((i) => i.status === "done");

  return (
    <>
      <h1>{t("upload.title")}</h1>
      <p className="lead">{t("upload.intro")}</p>

      <div
        className={`dropzone${dragging ? " dragging" : ""}`}
        role="group"
        aria-label={t("upload.dropzone_label")}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
      >
        <p className="dropzone-title">{t("upload.drop")}</p>
        <input ref={inputRef} id="file-input" className="sr-only" type="file" multiple accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg" onChange={onPick} />
        <label htmlFor="file-input" className="btn btn-primary">
          {t("upload.choose")}
        </label>
        <p className="hint">{t("upload.formats", { max: maxMb })}</p>
      </div>

      <div className="form-row">
        <div>
          <label htmlFor="ocr-lang">{t("upload.language")}</label>
          <select id="ocr-lang" value={language} onChange={(e) => setLanguage(e.target.value)} aria-describedby="lang-hint">
            {languages.map((l) => (
              <option key={l} value={l}>
                {has(`ocrlang.${l}`) ? t(`ocrlang.${l}` as MessageKey) : l}
              </option>
            ))}
            {languages.includes("fra") && languages.includes("eng") ? <option value="fra+eng">{`${t("ocrlang.fra")} + ${t("ocrlang.eng")}`}</option> : null}
          </select>
          <p id="lang-hint" className="hint">
            {t("upload.language_hint")}
          </p>
        </div>
        <div>
          <label htmlFor="folder">
            {t("upload.folder")} <span className="muted">({t("common.optional")})</span>
          </label>
          <input id="folder" type="text" maxLength={80} value={folder} placeholder={t("upload.folder_placeholder")} onChange={(e) => setFolder(e.target.value)} />
        </div>
      </div>

      <div aria-live="polite" className="sr-only">
        {announce}
      </div>

      {items.length > 0 ? (
        <section aria-labelledby="queue-title">
          <h2 id="queue-title">{t("upload.queue")}</h2>
          <ul className="upload-list">
            {items.map((i) => (
              <li key={i.id} className={`upload-item upload-${i.status}`}>
                <div className="upload-main">
                  <strong>{i.file.name}</strong> <span className="muted">({formatBytes(i.file.size)})</span>
                  <div>
                    {i.status === "uploading" ? (
                      <progress value={i.percent} max={100} aria-label={t("upload.progress", { name: i.file.name, percent: i.percent })} />
                    ) : null}
                    <span className={`badge badge-${i.status === "error" ? "failed" : i.status === "done" ? "completed" : "pending"}`}>{t(`upload.status.${i.status}` as MessageKey)}</span>
                    {i.error ? (
                      <span className="field-error" role="alert">
                        {" "}
                        {i.error}
                      </span>
                    ) : null}
                  </div>
                </div>
                <div className="upload-actions">
                  {i.doc ? (
                    <Link to={`/documents/${i.doc.id}`} className="btn">
                      {t("upload.open_doc")}
                    </Link>
                  ) : null}
                  {i.status !== "uploading" ? (
                    <button type="button" className="btn" aria-label={t("upload.remove", { name: i.file.name })} onClick={() => setItems((l) => l.filter((x) => x.id !== i.id))}>
                      ×
                    </button>
                  ) : null}
                </div>
              </li>
            ))}
          </ul>
          <div className="actions">
            <button type="button" className="btn btn-primary" disabled={queuedCount === 0} onClick={() => void start()}>
              {t("upload.start")}
            </button>
            {anyDone ? (
              <>
                <button type="button" className="btn" onClick={() => setItems((l) => l.filter((i) => i.status !== "done"))}>
                  {t("upload.clear_done")}
                </button>
                <Link className="btn" to="/documents">
                  {t("upload.view_library")}
                </Link>
              </>
            ) : null}
          </div>
        </section>
      ) : (
        <Alert kind="info">{t("upload.formats", { max: maxMb })}</Alert>
      )}
    </>
  );
}
