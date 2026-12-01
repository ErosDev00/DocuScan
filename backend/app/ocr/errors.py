from __future__ import annotations


class JobError(Exception):
    """Erreur de traitement. `code` est un code stable (traduit à l'affichage) ; `detail` est un
    court texte technique SANS contenu de document (nom de classe d'exception, par exemple)."""

    def __init__(self, code: str, detail: str | None = None):
        super().__init__(code)
        self.code = code
        self.detail = (detail or "")[:300] or None


class PermanentJobError(JobError):
    """Erreur définitive (fichier corrompu, langue absente...) : jamais relancée automatiquement."""


class RetryableJobError(JobError):
    """Erreur probablement temporaire : une nouvelle tentative est planifiée tant qu'il en reste."""


class DocumentGone(Exception):
    """Le document a été supprimé pendant le traitement : on s'arrête sans erreur."""
