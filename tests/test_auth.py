"""Authentication tests: signup, login, logout, guest, CSRF, verification."""
import re


def csrf_from(client, path):
    html = client.get(path).data.decode()
    m = re.search(r'name="csrf_token" value="([^"]+)"', html)
    return m.group(1) if m else ""


def test_signup_login_logout(client):
    tok = csrf_from(client, "/signup")
    r = client.post("/signup", data={
        "csrf_token": tok, "email": "alice@example.com",
        "password": "hunter22", "display_name": "Alice"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/dashboard")
    r = client.get("/dashboard")
    assert r.status_code == 200 and b"Alice" in r.data

    client.get("/logout")
    assert client.get("/dashboard").status_code == 302

    tok = csrf_from(client, "/login")
    r = client.post("/login", data={
        "csrf_token": tok, "email": "alice@example.com", "password": "hunter22"})
    assert r.status_code == 302
    assert client.get("/dashboard").status_code == 200


def test_duplicate_signup_rejected(client):
    tok = csrf_from(client, "/signup")
    client.post("/signup", data={"csrf_token": tok, "email": "bob@example.com",
                                 "password": "secret1", "display_name": "Bob"})
    client.get("/logout")
    tok = csrf_from(client, "/signup")
    r = client.post("/signup", data={"csrf_token": tok, "email": "bob@example.com",
                                     "password": "secret1", "display_name": "Bob"})
    assert b"already exists" in r.data


def test_weak_password_and_bad_email(client):
    tok = csrf_from(client, "/signup")
    r = client.post("/signup", data={"csrf_token": tok, "email": "not-an-email",
                                     "password": "secret1", "display_name": "X"})
    assert b"valid email" in r.data
    tok = csrf_from(client, "/signup")
    r = client.post("/signup", data={"csrf_token": tok, "email": "ok@example.com",
                                     "password": "123", "display_name": "X"})
    assert b"at least 6" in r.data


def test_wrong_password(client):
    tok = csrf_from(client, "/signup")
    client.post("/signup", data={"csrf_token": tok, "email": "c@example.com",
                                 "password": "secret1", "display_name": "C"})
    client.get("/logout")
    tok = csrf_from(client, "/login")
    r = client.post("/login", data={"csrf_token": tok, "email": "c@example.com",
                                    "password": "wrongpass"})
    assert b"Invalid email or password" in r.data


def test_guest_access(client):
    r = client.get("/guest")
    assert r.status_code == 302
    r = client.get("/dashboard")
    assert r.status_code == 200
    assert b"GUEST" in r.data and b"Mohammad Tashfeen" in r.data
    for path in ["/equipment", "/sensors", "/simulation", "/prediction",
                 "/alerts", "/reports", "/profile"]:
        assert client.get(path).status_code == 200, path


def test_guest_cannot_change_settings(client):
    client.get("/guest")
    tok = csrf_from(client, "/settings")
    r = client.post("/settings", data={
        "csrf_token": tok, "action": "profile", "display_name": "Hacker"},
        follow_redirects=True)
    assert b"Guest sessions cannot modify" in r.data


def test_csrf_required(client):
    r = client.post("/login", data={"csrf_token": "forged",
                                    "email": "a@b.co", "password": "x"})
    assert r.status_code == 400


def test_email_verification_token(client):
    tok = csrf_from(client, "/signup")
    r = client.post("/signup", data={"csrf_token": tok,
                                     "email": "dave@example.com",
                                     "password": "secret1",
                                     "display_name": "Dave"},
                    follow_redirects=True)
    html = r.data.decode()
    m = re.search(r"verify/([0-9a-f]{16})", html)
    assert m, "development verification token should be shown when SMTP is off"
    r = client.get(f"/verify/{m.group(1)}", follow_redirects=True)
    assert b"verified" in r.data.lower()
    r = client.get("/verify/deadbeefdeadbeef", follow_redirects=True)
    assert b"Invalid" in r.data


def test_google_login_honest_fallback(client):
    r = client.get("/login/google", follow_redirects=True)
    assert b"Google sign-in is NOT configured" in r.data


def test_password_hashing_unit():
    from backend.auth import hash_password, verify_password
    stored = hash_password("s3cret!")
    assert stored.startswith("pbkdf2:200000:")
    assert verify_password("s3cret!", stored)
    assert not verify_password("wrong", stored)
    assert not verify_password("s3cret!", "garbage")
