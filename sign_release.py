"""Crée et signe le manifeste de mise à jour (update.json + update.json.sig).

Usage : python sign_release.py <version> <chemin\\EditeurPDF.exe> <chemin\\signing_key.pem> <dossier_sortie>
"""
import hashlib
import json
import os
import sys

from cryptography.hazmat.primitives import serialization

import updater


def main():
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    version, exe, key_path, out = sys.argv[1:]
    v = updater.parse_version(version)
    if v is None:
        sys.exit("Version invalide.")
    if v != updater.parse_version(updater.VERSION):
        sys.exit(f"updater.VERSION ({updater.VERSION}) ne correspond pas à {version} : corrigez avant de publier.")
    h = hashlib.sha256()
    with open(exe, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    manifest = json.dumps({"app": "EditeurPDF", "version": version, "file": updater.EXE_NAME,
                           "sha256": h.hexdigest(), "size": os.path.getsize(exe)},
                          sort_keys=True, separators=(",", ":")).encode("utf-8")
    with open(key_path, "rb") as f:
        key = serialization.load_pem_private_key(f.read(), password=None)
    sig = key.sign(manifest)
    # contrôle : la signature doit être acceptée par la clé publique intégrée à l'application
    updater.verify_manifest(manifest, sig, v)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, updater.MANIFEST_NAME), "wb") as f:
        f.write(manifest)
    with open(os.path.join(out, updater.SIGNATURE_NAME), "wb") as f:
        f.write(sig)
    print("SHA256", h.hexdigest())


if __name__ == "__main__":
    main()
