"""Catalogue de messages (FR/EN) pour les erreurs de l'API et des tâches de traitement.

Le client envoie sa langue via l'en-tête Accept-Language ; les messages sont traduits
à la lecture (les tâches ne stockent que des codes d'erreur).
"""

from __future__ import annotations

SUPPORTED = ("fr", "en")

MESSAGES: dict[str, dict[str, str]] = {
    "fr": {
        "INTERNAL_ERROR": "Une erreur interne est survenue. Communiquez l'identifiant de requête à l'administrateur.",
        "VALIDATION_ERROR": "Les données envoyées ne sont pas valides.",
        "INVALID_QUERY": "La requête est invalide (vide ou trop longue).",
        "NOT_AUTHENTICATED": "Authentification requise. Veuillez vous connecter.",
        "SESSION_EXPIRED": "Votre session a expiré. Veuillez vous reconnecter.",
        "INVALID_CREDENTIALS": "Identifiants incorrects.",
        "ACCOUNT_DISABLED": "Identifiants incorrects.",
        "FORBIDDEN": "Vous n'avez pas le droit d'effectuer cette action.",
        "CSRF_FAILED": "Requête refusée (protection CSRF). Rechargez la page et réessayez.",
        "ORIGIN_NOT_ALLOWED": "Requête refusée : origine non autorisée.",
        "NOT_FOUND": "Ressource introuvable.",
        "DOCUMENT_NOT_FOUND": "Document introuvable.",
        "PAGE_NOT_FOUND": "Page introuvable dans ce document.",
        "USER_NOT_FOUND": "Utilisateur introuvable.",
        "REGISTRATION_DISABLED": "L'inscription est désactivée sur cette instance.",
        "EMAIL_TAKEN": "Impossible de créer ce compte avec cette adresse e-mail.",
        "WEAK_PASSWORD": "Mot de passe trop faible : au moins {min} caractères, avec des lettres et des chiffres.",
        "FILE_TOO_LARGE": "Fichier trop volumineux (maximum {max_mb} Mo).",
        "UNSUPPORTED_FILE_TYPE": "Format non pris en charge. Formats acceptés : PDF, PNG, JPG, JPEG.",
        "FILE_TYPE_MISMATCH": "Le contenu du fichier ne correspond pas à son extension.",
        "EMPTY_FILE": "Le fichier est vide.",
        "PDF_ENCRYPTED": "Ce PDF est protégé par un mot de passe et ne peut pas être traité.",
        "TOO_MANY_PAGES": "Ce document dépasse la limite de {max_pages} pages.",
        "IMAGE_TOO_LARGE": "Cette image est trop grande (nombre de pixels excessif).",
        "QUOTA_EXCEEDED": "Quota de stockage dépassé ({quota_mb} Mo). Supprimez des documents.",
        "DUPLICATE_DOCUMENT": "Ce fichier est déjà présent dans votre bibliothèque.",
        "JOB_ALREADY_ACTIVE": "Un traitement est déjà en cours pour ce document.",
        "RATE_LIMITED": "Trop de requêtes. Réessayez dans quelques instants.",
        "LANGUAGE_NOT_ALLOWED": "Langue OCR non autorisée ou non installée.",
        "INVALID_SETTING": "Paramètre invalide.",
        "LAST_ADMIN": "Impossible de retirer ou désactiver le dernier administrateur actif.",
        "SELF_ACTION": "Vous ne pouvez pas effectuer cette action sur votre propre compte.",
        # Erreurs de traitement (tâches)
        "FILE_MISSING": "Le fichier original est introuvable sur le serveur.",
        "FILE_INTEGRITY": "Le fichier stocké ne correspond plus à son empreinte (altération détectée).",
        "PDF_CORRUPTED": "Le PDF est endommagé ou illisible. Essayez de le ré-exporter puis de le réimporter.",
        "IMAGE_CORRUPTED": "L'image est endommagée ou illisible. Essayez de la reprendre ou de la réexporter.",
        "OCR_LANGUAGE_UNAVAILABLE": "La langue OCR demandée n'est pas installée sur le serveur.",
        "OCR_FAILED": "La reconnaissance de texte a échoué sur toutes les pages.",
        "OCR_PAGE_FAILED": "La reconnaissance de texte a échoué sur cette page.",
        "JOB_TIME_LIMIT": "Le traitement a dépassé la durée maximale autorisée.",
        "WORKER_INTERRUPTED": "Le traitement a été interrompu (redémarrage du service). Relancez-le.",
        "UNEXPECTED_ERROR": "Erreur technique inattendue pendant le traitement. Relancez-le ; si le problème persiste, contactez l'administrateur.",
        # Avertissements de page
        "EMPTY_PAGE": "Page vide ou sans texte détecté.",
        "LOW_TEXT": "Très peu de texte détecté sur cette page.",
        "LOW_CONFIDENCE": "Confiance OCR faible : le texte peut contenir des erreurs.",
    },
    "en": {
        "INTERNAL_ERROR": "An internal error occurred. Please give the request ID to the administrator.",
        "VALIDATION_ERROR": "The submitted data is not valid.",
        "INVALID_QUERY": "The query is invalid (empty or too long).",
        "NOT_AUTHENTICATED": "Authentication required. Please sign in.",
        "SESSION_EXPIRED": "Your session has expired. Please sign in again.",
        "INVALID_CREDENTIALS": "Incorrect credentials.",
        "ACCOUNT_DISABLED": "Incorrect credentials.",
        "FORBIDDEN": "You are not allowed to perform this action.",
        "CSRF_FAILED": "Request rejected (CSRF protection). Reload the page and try again.",
        "ORIGIN_NOT_ALLOWED": "Request rejected: origin not allowed.",
        "NOT_FOUND": "Resource not found.",
        "DOCUMENT_NOT_FOUND": "Document not found.",
        "PAGE_NOT_FOUND": "Page not found in this document.",
        "USER_NOT_FOUND": "User not found.",
        "REGISTRATION_DISABLED": "Registration is disabled on this instance.",
        "EMAIL_TAKEN": "This account cannot be created with this email address.",
        "WEAK_PASSWORD": "Password too weak: at least {min} characters, with letters and digits.",
        "FILE_TOO_LARGE": "File too large (maximum {max_mb} MB).",
        "UNSUPPORTED_FILE_TYPE": "Unsupported format. Accepted formats: PDF, PNG, JPG, JPEG.",
        "FILE_TYPE_MISMATCH": "The file content does not match its extension.",
        "EMPTY_FILE": "The file is empty.",
        "PDF_ENCRYPTED": "This PDF is password-protected and cannot be processed.",
        "TOO_MANY_PAGES": "This document exceeds the {max_pages}-page limit.",
        "IMAGE_TOO_LARGE": "This image is too large (excessive pixel count).",
        "QUOTA_EXCEEDED": "Storage quota exceeded ({quota_mb} MB). Delete some documents.",
        "DUPLICATE_DOCUMENT": "This file is already in your library.",
        "JOB_ALREADY_ACTIVE": "A processing job is already active for this document.",
        "RATE_LIMITED": "Too many requests. Please try again shortly.",
        "LANGUAGE_NOT_ALLOWED": "OCR language not allowed or not installed.",
        "INVALID_SETTING": "Invalid setting.",
        "LAST_ADMIN": "The last active administrator cannot be removed or disabled.",
        "SELF_ACTION": "You cannot perform this action on your own account.",
        "FILE_MISSING": "The original file could not be found on the server.",
        "FILE_INTEGRITY": "The stored file no longer matches its fingerprint (tampering detected).",
        "PDF_CORRUPTED": "The PDF is damaged or unreadable. Try re-exporting it and uploading it again.",
        "IMAGE_CORRUPTED": "The image is damaged or unreadable. Try retaking or re-exporting it.",
        "OCR_LANGUAGE_UNAVAILABLE": "The requested OCR language is not installed on the server.",
        "OCR_FAILED": "Text recognition failed on every page.",
        "OCR_PAGE_FAILED": "Text recognition failed on this page.",
        "JOB_TIME_LIMIT": "Processing exceeded the maximum allowed duration.",
        "WORKER_INTERRUPTED": "Processing was interrupted (service restart). Please run it again.",
        "UNEXPECTED_ERROR": "Unexpected technical error during processing. Run it again; if it persists, contact the administrator.",
        "EMPTY_PAGE": "Empty page or no text detected.",
        "LOW_TEXT": "Very little text detected on this page.",
        "LOW_CONFIDENCE": "Low OCR confidence: the text may contain errors.",
    },
}


def parse_accept_language(header: str | None, default: str = "fr") -> str:
    """Retourne 'fr' ou 'en' à partir d'un en-tête Accept-Language."""
    if not header:
        return default
    best, best_q = default, -1.0
    for part in header.split(","):
        piece = part.strip()
        if not piece:
            continue
        tag, _, q = piece.partition(";q=")
        try:
            quality = float(q) if q else 1.0
        except ValueError:
            quality = 0.0
        code = tag.strip().lower()[:2]
        if code in SUPPORTED and quality > best_q:
            best, best_q = code, quality
    return best


def translate(code: str, lang: str = "fr", **params: object) -> str:
    table = MESSAGES.get(lang) or MESSAGES["fr"]
    template = table.get(code) or MESSAGES["fr"].get(code) or code
    try:
        return template.format(**params)
    except (KeyError, IndexError):
        return template
