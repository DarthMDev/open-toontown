"""The server's sign-in service: /auth (check or create an account), /setrecovery and /recover (forgot-password answers)."""
import urllib.error
import urllib.request


def _request(server, path, body, timeout=20):
    req = urllib.request.Request(server.rstrip("/") + path, data=body.encode("utf8"), method="POST",
                                 headers={"Content-Type": "text/plain", "User-Agent": "TTAnywhere-native"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf8", "replace").strip(), r.headers.get("X-TTA-Token", "")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf8", "replace").strip(), ""
    except Exception as e:
        return 0, "Can't reach the server (%s)." % (getattr(e, "reason", e),), ""


def _post(server, path, body, timeout=20):
    status, text, _ = _request(server, path, body, timeout)
    return status, text


def token_user(token):
    """Read the account from a token; authenticity is always checked by the server."""
    parts = token.split("|")
    if len(parts) != 4 or not parts[0] or not parts[1].isdigit() or not parts[2].isdigit() or not parts[3]:
        return ""
    return parts[0]


def authenticate(server, user, password="", saved_token=""):
    """Sign in or refresh a session, retaining the current server's token header."""
    user = user.strip().lower()
    if not user or any(c in user for c in ":\r\n|"):
        return {"ok": False, "message": "Enter your toon name.", "rejected": False}
    if password:
        path, body = "/auth", "%s:%s" % (user, password)
    elif saved_token and token_user(saved_token) == user:
        path, body = "/auth/token", saved_token
    else:
        return {"ok": False, "message": "Enter your password to sign in.", "rejected": False}
    status, text, token = _request(server, path, body)
    if status != 200:
        return {"ok": False, "message": text or "Sign-in failed.", "rejected": status in (401, 403)}
    if token_user(token) != user:
        return {"ok": False, "message": "Server did not return a valid play token.", "rejected": False}
    return {"ok": True, "token": token, "user": user, "needs_recovery_setup": text == "setup"}


def sign_in(server, user, password):
    """-> (ok, text): on success text is 'ok' or 'setup' (the account has no recovery answers yet); otherwise a message for the player."""
    status, text = _post(server, "/auth", "%s:%s" % (user, password))
    return status == 200, text


def set_recovery(server, user, password, nickname, toon):
    status, text = _post(server, "/setrecovery", "%s:%s\n%s\n%s" % (user, password, nickname, toon))
    return status == 200, text


def recover(server, user, nickname, toon, new_password):
    status, text = _post(server, "/recover", "\n".join((user, nickname, toon, new_password)))
    return status == 200, text
