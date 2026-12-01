import { ApiError } from "../api/client";
import type { MessageKey } from "../i18n/fr";

/** Message à afficher : celui du serveur (déjà traduit selon Accept-Language), sinon un message local. */
export function errorText(err: unknown, t: (k: MessageKey) => string): string {
  if (err instanceof ApiError) {
    if (err.code === "NETWORK") return t("error.network");
    if (err.code === "SESSION_EXPIRED") return t("error.session_expired");
    return err.message || t("error.generic");
  }
  return t("error.generic");
}
