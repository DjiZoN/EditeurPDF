"""Vérification et installation des mises à jour.

Modèle de sécurité :
- Adresse fixe codée en dur (dépôt GitHub officiel), HTTPS uniquement, certificat vérifié.
  Les redirections ne sont suivies que vers les domaines de GitHub, en HTTPS.
- Chaque release contient un manifeste (update.json : version, taille, empreinte SHA-256 de l'exe)
  SIGNÉ avec une clé Ed25519 privée qui ne quitte jamais l'ordinateur du développeur.
  L'application contient seulement la clé PUBLIQUE : même un pirate qui prendrait le contrôle
  du compte GitHub ne pourrait pas produire une signature valide.
- Ordre des contrôles : signature du manifeste -> version du manifeste == version annoncée
  (empêche de rejouer un ancien manifeste) -> taille -> SHA-256 de l'exe téléchargé.
  Au moindre échec, rien n'est installé et le fichier téléchargé est supprimé.
- Installation : l'exe vérifié remplace l'ancien (renommé en .old, restauré en cas d'erreur),
  puis l'application propose de redémarrer.
- Aucun secret dans l'application, aucune donnée personnelle envoyée.
"""
import base64
import hashlib
import hmac
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request

from PySide6.QtCore import QThread, Signal

VERSION = "0.40"
REPO = "DjiZoN/EditeurPDF"
API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES_URL = f"https://github.com/{REPO}/releases/latest"
DOWNLOAD_URL = f"https://github.com/{REPO}/releases/download/{{tag}}/{{name}}"
EXE_NAME = "EditeurPDF.exe"
MANIFEST_NAME = "update.json"
SIGNATURE_NAME = "update.json.sig"

# Nouveautés affichées après une mise à jour (texte intégré à l'application, jamais lu sur Internet).
# Ajoutez une entrée à chaque nouvelle version, la plus récente en premier.
CHANGELOG = [
    ("0.40", [
        "Éditeur PDF est maintenant prêt pour le Microsoft Store : installée depuis le Store, "
        "l'application est reconnue par Windows et se met à jour automatiquement.",
        "Le projet est publié sous licence libre AGPL-3.0.",
    ]),
    ("0.39", [
        "Onglets : ouvrez plusieurs PDF en même temps et passez de l'un à l'autre en un clic "
        "(Ctrl+Tab). Chaque onglet garde son zoom, sa position et son historique d'annulation.",
        "Glissez un PDF sur l'aperçu des pages, à droite : ses pages sont ajoutées au document "
        "ouvert, à l'endroit où vous le lâchez.",
        "Ouvrir plusieurs fichiers d'un coup, et Ctrl+W pour fermer un onglet.",
    ]),
    ("0.38", [
        "Nouvelle fenêtre « Quoi de neuf » : après chaque mise à jour, elle explique ce qui a changé.",
        "Correctif : l'outil « Modifier texte » ne plante plus sur certains PDF (erreur « fontbuffer »). "
        "En cas d'échec, votre document n'était pas modifié.",
        "Le texte modifié conserve plus souvent la police d'origine du document.",
    ]),
    ("0.37", [
        "Mise à jour en un clic : le bouton rouge télécharge, vérifie et installe la nouvelle version, "
        "puis propose de redémarrer.",
        "Les mises à jour sont signées : seule une version publiée par le développeur peut être installée.",
    ]),
    ("0.36", ["Message de bienvenue au premier lancement."]),
]


def changes_since(previous):
    """Nouveautés des versions plus récentes que `previous` (None : seulement la version actuelle)."""
    cur = parse_version(VERSION)
    prev = parse_version(previous) if previous else None
    out = []
    for ver, items in CHANGELOG:
        v = parse_version(ver)
        if v is None or v > cur:
            continue
        if (prev is None and v == cur) or (prev is not None and v > prev):
            out.append((fmt(v), items))
    return out


# Clé publique Ed25519 (la clé privée correspondante n'est jamais publiée).
PUBLIC_KEY_B64 = "Ng9Rx1PDmTBhfC+63j9Fa1tyx9pvXOKeppN1OZ8W9Fc="

ALLOWED_HOSTS = {"github.com", "api.github.com", "objects.githubusercontent.com",
                 "release-assets.githubusercontent.com", "github-releases.githubusercontent.com"}

_VERSION_RE = re.compile(r"^[vV]?(\d{1,4})\.(\d{1,4})(?:\.(\d{1,4}))?$")
_SHA_RE = re.compile(r"^[0-9a-f]{64}$")
_MAX_API = 256 * 1024
_MAX_MANIFEST = 16 * 1024
_MAX_SIG = 1024
_MAX_EXE = 400 * 1024 * 1024
USER_AGENT = "EditeurPDF-updater"


class UpdateError(Exception):
    """Erreur avec un message clair pour l'utilisateur."""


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


# ------------------------------------------------------------------ réseau sûr
class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _check_url(url):
    u = urllib.parse.urlparse(url)
    if u.scheme != "https" or (u.hostname or "").lower() not in ALLOWED_HOSTS:
        raise UpdateError("Adresse de téléchargement refusée (hors GitHub).")


def _opener():
    ctx = ssl.create_default_context()  # vérifie certificat et nom d'hôte
    return urllib.request.build_opener(_SafeRedirect(), urllib.request.HTTPSHandler(context=ctx))


def _open(url, accept="application/octet-stream", timeout=20):
    _check_url(url)
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": USER_AGENT})
    resp = _opener().open(req, timeout=timeout)
    _check_url(resp.geturl())
    if resp.status != 200:
        raise UpdateError(f"Réponse inattendue du serveur ({resp.status}).")
    return resp


def _read_small(url, limit, accept="application/octet-stream"):
    with _open(url, accept) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise UpdateError("Réponse du serveur trop grande.")
    return data


# ------------------------------------------------------------------ vérification
def fetch_latest():
    """Retourne (version_tuple, tag) de la dernière release stable publiée."""
    info = json.loads(_read_small(API_URL, _MAX_API, "application/vnd.github+json").decode("utf-8"))
    if info.get("draft") or info.get("prerelease"):
        raise UpdateError("Pas de version stable.")
    tag = info.get("tag_name")
    v = parse_version(tag)
    if v is None:
        raise UpdateError("Numéro de version invalide.")
    return v, tag.strip()


def verify_manifest(data, sig, expected_version, public_key_b64=PUBLIC_KEY_B64):
    """Vérifie la signature Ed25519 puis le contenu du manifeste. Retourne (sha256, taille)."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    try:
        Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key_b64)).verify(sig, data)
    except (InvalidSignature, ValueError):
        raise UpdateError("Signature invalide : cette mise à jour ne vient pas du développeur. "
                          "Installation annulée.")
    try:
        m = json.loads(data.decode("utf-8"))
    except Exception:
        raise UpdateError("Manifeste illisible.")
    if m.get("app") != "EditeurPDF" or m.get("file") != EXE_NAME:
        raise UpdateError("Manifeste destiné à une autre application.")
    if parse_version(str(m.get("version", ""))) != expected_version:
        raise UpdateError("La version signée ne correspond pas à la version annoncée.")
    sha, size = str(m.get("sha256", "")).lower(), m.get("size")
    if not _SHA_RE.match(sha) or not isinstance(size, int) or not (0 < size <= _MAX_EXE):
        raise UpdateError("Manifeste invalide.")
    return sha, size


def _is_store_install():
    """Vrai si l'application tourne depuis un paquet MSIX (installation par le Microsoft Store).

    Dans ce cas, c'est le Store qui installe les mises à jour : l'application ne se connecte pas
    à Internet et n'essaie jamais de se remplacer elle-même (règles du Store)."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        length = ctypes.c_uint32(0)
        rc = ctypes.windll.kernel32.GetCurrentPackageFullName(ctypes.byref(length), None)
        return rc != 15700  # 15700 = APPMODEL_ERROR_NO_PACKAGE : exe ordinaire
    except Exception:
        return False


STORE = _is_store_install()


def can_self_update():
    """Possible seulement pour l'exe compilé distribué par GitHub (pas le Store, pas le code source)."""
    return (not STORE and bool(getattr(sys, "frozen", False))
            and sys.executable.lower().endswith(".exe"))


def cleanup_previous():
    """Au démarrage : supprime l'ancienne version (.old) et un téléchargement interrompu (.new)."""
    if not can_self_update():
        return
    for suffix in (".old", ".new"):
        try:
            os.remove(sys.executable + suffix)
        except OSError:
            pass


def download_and_install(tag, version, progress=lambda pct: None, stage=lambda s: None):
    """Télécharge, vérifie et installe la version `tag`. Retourne le chemin de l'exe installé."""
    exe = os.path.abspath(sys.executable)
    new, old = exe + ".new", exe + ".old"
    url = lambda name: DOWNLOAD_URL.format(tag=urllib.parse.quote(tag), name=name)

    stage("Vérification de la signature…")
    manifest = _read_small(url(MANIFEST_NAME), _MAX_MANIFEST)
    sig = _read_small(url(SIGNATURE_NAME), _MAX_SIG)
    sha, size = verify_manifest(manifest, sig, version)

    stage("Téléchargement…")
    h = hashlib.sha256()
    got = 0
    try:
        with _open(url(EXE_NAME), timeout=60) as r, open(new, "wb") as f:
            while True:
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                got += len(chunk)
                if got > size:
                    raise UpdateError("Fichier plus gros que prévu : installation annulée.")
                h.update(chunk)
                f.write(chunk)
                progress(int(got * 100 / size))
        if got != size:
            raise UpdateError("Téléchargement incomplet : installation annulée.")
        stage("Vérification de l'empreinte…")
        if not hmac.compare_digest(h.hexdigest(), sha):
            raise UpdateError("Empreinte SHA-256 incorrecte : fichier modifié ou corrompu. Installation annulée.")
    except PermissionError:
        _silent_remove(new)
        raise UpdateError("Impossible d'écrire dans le dossier de l'application "
                          f"({os.path.dirname(exe)}). Déplacez EditeurPDF.exe dans un dossier personnel "
                          "(ex. Documents) ou mettez-le à jour manuellement.")
    except BaseException:
        _silent_remove(new)
        raise

    stage("Installation…")
    _silent_remove(old)
    try:
        os.replace(exe, old)  # Windows permet de renommer un exe en cours d'exécution
    except OSError:
        _silent_remove(new)
        raise UpdateError("Impossible de remplacer l'application (fichier verrouillé).")
    try:
        os.replace(new, exe)
    except OSError:
        os.replace(old, exe)  # retour à l'ancienne version
        _silent_remove(new)
        raise UpdateError("Installation impossible : l'ancienne version a été conservée.")
    return exe


def _silent_remove(path):
    try:
        os.remove(path)
    except OSError:
        pass


# ------------------------------------------------------------------ threads Qt
class UpdateChecker(QThread):
    """Vérifie en arrière-plan (l'interface n'est jamais bloquée)."""
    done = Signal(str, object, str)  # état ("update" | "uptodate" | "error"), version, tag

    def run(self):
        current = parse_version(VERSION)
        try:
            latest, tag = fetch_latest()
        except Exception:
            self.done.emit("error", None, "")
            return
        self.done.emit("update" if latest > current else "uptodate", latest, tag)


class UpdateInstaller(QThread):
    progress = Signal(int)
    stage = Signal(str)
    finished_ok = Signal(str)
    failed = Signal(str)

    def __init__(self, tag, version, parent=None):
        super().__init__(parent)
        self.tag, self.version = tag, version

    def run(self):
        try:
            path = download_and_install(self.tag, self.version, self.progress.emit, self.stage.emit)
        except UpdateError as e:
            self.failed.emit(str(e))
        except Exception as e:
            self.failed.emit(f"La mise à jour a échoué : {e}")
        else:
            self.finished_ok.emit(path)
