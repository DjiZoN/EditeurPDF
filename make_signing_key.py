"""Crée la paire de clés Ed25519 qui signe les mises à jour.

Usage : python make_signing_key.py "C:\\chemin\\vers\\dossier"

- La clé PRIVÉE (signing_key.pem) reste dans ce dossier : ne la partagez jamais,
  ne la mettez jamais sur GitHub, et faites-en une copie de sauvegarde.
- La clé PUBLIQUE affichée doit être copiée dans updater.py (PUBLIC_KEY_B64).
"""
import base64
import os
import sys

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    folder = sys.argv[1]
    path = os.path.join(folder, "signing_key.pem")
    if os.path.exists(path):
        sys.exit(f"Une clé existe déjà : {path}\nJe ne l'écrase pas (vous perdriez la possibilité de publier).")
    os.makedirs(folder, exist_ok=True)
    key = Ed25519PrivateKey.generate()
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                            serialization.NoEncryption())
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(pem)
    pub = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    print("Clé privée :", path)
    print("PUBLIC_KEY_B64 =", base64.b64encode(pub).decode())


if __name__ == "__main__":
    main()
