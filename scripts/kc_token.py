"""Obtenir un vrai jeton Keycloak sans émulateur (équivalent Python de kc-token.php).

Joue le flux navigateur complet : Authorization Code + PKCE S256 + mot de passe + TOTP,
avec le scope `organization:<org>`, puis échange le code contre les jetons (JSON sur stdout).

Usage :
    python scripts/kc_token.py <user> <password> <org_alias> [client_id]

Variables d'environnement :
    KC_ISSUER   issuer du realm (défaut : Keycloak Railway de test)
    TOTP_STATE  fichier d'état TOTP (défaut : scripts/.totp/<user>-railway.json)

Le TOTP doit déjà être configuré et son secret connu : fichier JSON
{"secret_raw_b64": "<secret brut en base64>"} (ignoré par git). La première
configuration TOTP n'est pas gérée ici : utiliser kc-token.php ou l'app.

Dépendance : requests.
"""
import base64
import hashlib
import hmac
import html
import json
import os
import re
import struct
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import requests

ISSUER = os.environ.get(
    "KC_ISSUER", "https://keycloak-production-6a380cc0.up.railway.app/realms/plateforme"
).rstrip("/")
REDIRECT = "com.example.pocapp://login-callback"

if len(sys.argv) < 4:
    sys.exit(__doc__)
user, password, org = sys.argv[1:4]
client_id = sys.argv[4] if len(sys.argv) > 4 else "projet-1"
state_file = Path(
    os.environ.get("TOTP_STATE", Path(__file__).parent / ".totp" / f"{user}-railway.json")
)


def b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def next_code() -> str:
    """Code TOTP d'une fenêtre jamais utilisée (Keycloak refuse la réutilisation)."""
    if not state_file.is_file():
        sys.exit(f"Secret TOTP introuvable : {state_file}")
    state = json.loads(state_file.read_text())
    key = base64.b64decode(state["secret_raw_b64"])
    window = int(time.time()) // 30
    while window <= state.get("last_window", -1) or 30 - int(time.time()) % 30 < 3:
        print("Attente de la prochaine fenêtre TOTP...", file=sys.stderr)
        time.sleep(1)
        window = int(time.time()) // 30
    state["last_window"] = window
    state_file.write_text(json.dumps(state))
    digest = hmac.new(key, struct.pack(">Q", window), hashlib.sha1).digest()
    offset = digest[-1] & 15
    value = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return "%06d" % (value % 10**6)


def form_action(page: str, form_id: str):
    m = re.search(r'<form[^>]*id="%s"[^>]*action="([^"]+)"' % form_id, page, re.S) or re.search(
        r'<form[^>]*action="([^"]+)"[^>]*id="%s"' % form_id, page, re.S
    )
    return html.unescape(m.group(1)) if m else None


session = requests.Session()
verifier = b64url(os.urandom(32))
challenge = b64url(hashlib.sha256(verifier.encode()).digest())
resp = session.get(
    f"{ISSUER}/protocol/openid-connect/auth?"
    + urlencode({
        "client_id": client_id,
        "redirect_uri": REDIRECT,
        "response_type": "code",
        "scope": f"openid organization:{org}",
        "state": b64url(os.urandom(16)),
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }),
    allow_redirects=False,
    timeout=15,
)

code = None
for _ in range(10):
    location = resp.headers.get("Location")
    if location:
        if location.startswith(REDIRECT):
            query = parse_qs(urlparse(location).query)
            if "error" in query:
                sys.exit(f"Erreur OIDC : {query}")
            code = query["code"][0]
            break
        resp = session.get(location, allow_redirects=False, timeout=15)
        continue
    # Keycloak peut demander l'identifiant puis le mot de passe en deux pages.
    if action := form_action(resp.text, "kc-form-login"):
        print("-> formulaire mot de passe", file=sys.stderr)
        resp = session.post(action, data={"username": user, "password": password, "credentialId": ""},
                            allow_redirects=False, timeout=15)
        continue
    if action := form_action(resp.text, "kc-otp-login-form"):
        print("-> saisie du code TOTP", file=sys.stderr)
        resp = session.post(action, data={"otp": next_code()}, allow_redirects=False, timeout=15)
        continue
    if form_action(resp.text, "kc-totp-settings-form"):
        sys.exit("TOTP pas encore configuré pour ce compte : utiliser kc-token.php ou l'app.")
    sys.exit(f"Page inattendue (HTTP {resp.status_code}).")

if code is None:
    sys.exit("Pas de code d'autorisation obtenu.")

tokens = session.post(
    f"{ISSUER}/protocol/openid-connect/token",
    data={
        "grant_type": "authorization_code",
        "code": code,
        "client_id": client_id,
        "redirect_uri": REDIRECT,
        "code_verifier": verifier,
    },
    timeout=15,
)
if tokens.status_code != 200:
    sys.exit(f"Échange du code refusé : {tokens.text}")
print(tokens.text)
