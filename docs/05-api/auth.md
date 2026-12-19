# Logins

Logging in and out. Every other endpoint (except [`/api/health`](settings-and-health.md#health-check)) needs a login and only ever reads or writes the logged-in user's data.

**Code:** [`routers/auth.py`](../../backend/app/routers/auth.py), [`app/auth.py`](../../backend/app/auth.py) (see [Core modules → auth.py](../04-backend/core-modules.md#authpy))

---

## How it works

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as API
    participant D as Database
    B->>A: POST /api/auth/login with username and password
    A->>D: find user, check scrypt hash
    A->>D: insert login_sessions row with SHA-256 of a new random token
    A-->>B: 200 and Set-Cookie lift_session=token
    B->>A: GET /api/today with the cookie
    A->>D: find unexpired session by token hash
    A-->>B: 200, only this user's data
```

- **Who can log in:** the owner (blank username, blank password, created by migration `0007_users`) and anyone added with [`scripts/create_user.py`](../07-operations/docker-and-deployment.md#adding-a-login). There's no sign-up endpoint.
- **The cookie** is `HttpOnly` (page scripts can't read it), `Secure` (HTTPS only, plus `http://localhost` in development) and `SameSite=Lax` (other sites can't make logged-in POST, PATCH or DELETE requests). It lasts **365 days**.
- **The database stores only a hash** of each token, so a backup can't be used to log in. Passwords are stored as scrypt hashes with a random salt.
- **Separate data:** every table has a `user_id`. Another user's id gives **404**, exactly like an id that doesn't exist.

---

## Log in
`POST /api/auth/login`

**Body:**

| Field | Type | Rules |
| --- | --- | --- |
| `username` | string | Up to 100 characters. Matched **ignoring case and surrounding spaces** (`" Mom "` finds `mom`). May be blank. |
| `password` | string | Up to 200 characters. **Case-sensitive.** May be blank. |

```json
{"username": "mom", "password": "mom"}
```

**Response 200** sets the `lift_session` cookie and returns the user:
```json
{"id": 2, "username": "mom"}
```

**Errors:** **401** `{"detail": "Wrong username or password"}`, the same for an unknown user and a wrong password.

Logging in on another device creates another session; both stay logged in.

---

## Log out
`POST /api/auth/logout`

Deletes this device's session and clears the cookie. Other devices stay logged in. **204** with an empty body, also when you weren't logged in.

---

## Who is logged in
`GET /api/auth/me`

**Response 200:**
```json
{"id": 1, "username": ""}
```

**401** `{"detail": "Not logged in"}` when there's no cookie, the token is unknown, or the session has expired. Every other data endpoint answers the same 401 in those cases.

---

## Trying it with curl

```bash
curl -c jar -H 'content-type: application/json' \
  -d '{"username":"","password":""}' localhost:8000/api/auth/login
curl -b jar localhost:8000/api/settings
```

curl saves the cookie as Secure. If it isn't sent back over plain `http://localhost`, use the browser or `/docs` instead.
