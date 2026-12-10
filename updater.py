"""Vérification des mises à jour (lecture seule).

Sécurité :
- L'application ne télécharge et n'exécute JAMAIS rien automatiquement : elle lit seulement le numéro
  de la dernière version publiée. La mise à jour se fait à la main depuis la page GitHub officielle.
- Connexion HTTPS uniquement, certificat vérifié (contexte SSL par défaut), adresse fixe codée en dur.
- Aucun secret / jeton dans l'application, aucune donnée personnelle envoyée (User-Agent générique).
- Réponse limitée en taille, délai d'attente court, numéro de version validé par expression régulière ;
  tout ce qui n'est pas strictement « V0.35 » / « v1.2.3 » est ignoré.
- La page ouverte par le bouton est toujours l'adresse fixe ci-dessous, jamais un lien venant du réseau.
"""
import json
import re
import ssl
import urllib.request

from PySide6.QtCore import QObject, QThread, Signal

VERSION = "0.36"
REPO = "DjiZoN/EditeurPDF"
API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES_URL = f"https://github.com/{REPO}/releases/latest"

_VERSION_RE = re.compile(r"^[vV]?(\d{1,4})\.(\d{1,4})(?:\.(\d{1,4}))?$")
_MAX_BYTES = 256 * 1024


def parse_version(text):
    """'v0.35' -> (0, 35, 0) ; None si le format n'est pas strictement valide."""
    if not isinstance(text, str):
        return None
    m = _VERSION_RE.match(text.strip())
    if not m:
        return None
    return tuple(int(g or 0) for g in m.groups())


def fmt(v):
    return "V" + ".".join(str(x) for x in (v if v[2] else v[:2]))


def fetch_latest(timeout=6.0):
    """Retourne le tuple de version de la dernière release publiée (lève une exception si échec)."""
    ctx = ssl.create_default_context()  # vérifie le certificat et le nom d'hôte
    req = urllib.request.Request(API_URL, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "EditeurPDF-update-check",
    })
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
        if r.status != 200:
            raise RuntimeError(f"HTTP {r.status}")
        data = r.read(_MAX_BYTES + 1)
    if len(data) > _MAX_BYTES:
        raise RuntimeError("réponse trop grande")
    info = json.loads(data.decode("utf-8"))
    if info.get("draft") or info.get("prerelease"):
        raise RuntimeError("pas de version stable")
    v = parse_version(info.get("tag_name"))
    if v is None:
        raise RuntimeError("numéro de version invalide")
    return v


class UpdateChecker(QThread):
    """Vérifie en arrière-plan (l'interface n'est jamais bloquée)."""
    done = Signal(str, object)  # état ("update" | "uptodate" | "error"), dernière version

    def run(self):
        current = parse_version(VERSION)
        try:
            latest = fetch_latest()
        except Exception:
            self.done.emit("error", None)
            return
        self.done.emit("update" if latest > current else "uptodate", latest)
