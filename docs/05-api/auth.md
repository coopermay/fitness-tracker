# Logins

Logging in, approving new devices by email, and logging out. Every other endpoint (except [`/api/health`](settings-and-health.md#health-check)) needs an **approved** login and only ever reads or writes the logged-in user's data.

**Code:** [`routers/auth.py`](../../backend/app/routers/auth.py), [`app/auth.py`](../../backend/app/auth.py), [`app/approvals.py`](../../backend/app/approvals.py) (see [Core modules → auth.py](../04-backend/core-modules.md#authpy) and [approvals.py](../04-backend/core-modules.md#approvalspy))

---

## How it works

```mermaid
sequenceDiagram
    participant P as New phone
    participant A as API
    participant E as Owner's email
    participant O as Owner's browser
    P->>A: POST /api/auth/login with username and password
    A->>A: check scrypt hash, store a pending session
    A->>E: email with device, IP and approval link
    A-->>P: 202 pending and Set-Cookie lift_session
    loop every 3 seconds
        P->>A: GET /api/auth/me
        A-->>P: 403 Waiting for approval
    end
    E->>O: owner opens the link
    O->>A: GET /api/auth/approvals/token
    O->>A: POST /api/auth/approvals/token with approve true
    P->>A: GET /api/auth/me
    A-->>P: 200 and the user, the app opens
```

- **Who can log in:** the owner (blank username, blank password, created by migration `0007_users`) and anyone added with [`scripts/create_user.py`](../07-operations/docker-and-deployment.md#adding-a-login). There's no sign-up endpoint.
- **Every new device needs the owner's approval**, including the owner's own. The password only decides *which* account; the approval is what lets a device in. That's why blank and simple passwords are acceptable even on the public internet.
- **The approval link** is a separate random token. It works for **15 minutes** and **once**, and needs no login: whoever has the link can decide, so it only goes to the owner's inbox. Its address comes from the `APP_URL` setting, never from the request.
- **At most 5 approval emails per hour per account** (correct logins). More get **429**, so bots that find the login page can't flood the inbox. It's per account so that a bot using up the blank owner login's allowance can't lock Mom out. Wrong passwords send nothing.
- **The cookie** is `HttpOnly` (page scripts can't read it), `Secure` (HTTPS only, plus `http://localhost` in development) and `SameSite=Lax` (other sites can't make logged-in POST, PATCH or DELETE requests). It lasts **365 days**.
- **The database stores only hashes** of the session and approval tokens, so a backup can't be used to log in. Passwords are stored as scrypt hashes with a random salt.
- **Separate data:** every table has a `user_id`. Another user's id gives **404**, exactly like an id that doesn't exist.
- **Without email settings** (local development, or before the Gmail App Password is set up) the email is printed to the server log, so the link can be copied from there. See [Backend configuration](../04-backend/configuration.md#environment-variables).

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

**Response 202** sets the `lift_session` cookie (for a login that isn't usable yet) and emails the owner:
```json
{"username": "mom", "status": "pending"}
```

The email:
```text
Subject: Lift Tracker: approve a login for mom?

Someone logged in to Lift Tracker as mom.

Device: iPhone, Safari
IP address: 203.0.113.7

Open this link within 15 minutes to approve or deny it:
https://homelab.taild92ca0.ts.net/approve/PN_P12JR9VH-oVW1zAnED3FRUCeIUw8VvkDwT4ABdMM

If you don't know who this is, tap Deny, or ignore this email and the link expires.
```

The device name is a rough reading of the browser's User-Agent; the IP address is the first `X-Forwarded-For` entry (set by Tailscale and nginx). Both are only for the owner's information and can be faked.

**Errors:**

| Status | When |
| --- | --- |
| 401 `"Wrong username or password"` | Unknown user or wrong password (the same message for both). No email. |
| 429 `"Too many logins right now. Try again in an hour."` | 5 approval emails were already sent for this account in the last hour |
| 503 `"Couldn't send the approval email. Try again later."` | Gmail refused or couldn't be reached. The pending login is deleted. |

---

## Who is logged in
`GET /api/auth/me`

**Response 200**, once this device's login is approved:
```json
{"id": 1, "username": ""}
```

| Status | When |
| --- | --- |
| 403 `"Waiting for approval"` | This device logged in and the link hasn't been used yet |
| 401 `"Not logged in"` | No cookie, an unknown token, a session older than a year, a denied login, or a link that expired before anyone approved it |

Every other data endpoint answers 401 for a login that's still waiting.

---

## See a login request
`GET /api/auth/approvals/{token}`

`token` is the last part of the emailed link. No login needed.

**Response 200:**
```json
{
  "username": "",
  "device": "Mac, Chrome",
  "ip_address": "127.0.0.1",
  "requested_at": "2026-12-19T20:54:25.123456Z",
  "status": "pending"
}
```

`status` is `pending`, `approved` or `expired`. **404** if the link is unknown, including after the login was denied (the login no longer exists).

---

## Approve or deny
`POST /api/auth/approvals/{token}`

**Body:** `{"approve": true}` or `{"approve": false}`. No login needed.

**Response 200:** the same shape as above, with `status` `approved` (that device can now use the app) or `denied` (its login is deleted; it's back to the login page).

**409** `"This login is already approved."` or `"… already expired."` if the link was used or has expired. **404** for an unknown link.

Approving doesn't log in the browser that approved; it only lets the waiting device in.

---

## Log out
`POST /api/auth/logout`

Deletes this device's login and clears the cookie. Also cancels a login that's waiting for approval. Other devices stay logged in. **204** with an empty body, also when you weren't logged in.

---

## Trying it with curl

```bash
curl -c jar -H 'content-type: application/json' \
  -d '{"username":"","password":""}' localhost:8000/api/auth/login
# copy the token from the "Approval email NOT sent" lines in the uvicorn output, then:
curl -H 'content-type: application/json' -d '{"approve":true}' \
  localhost:8000/api/auth/approvals/<token>
curl -b jar localhost:8000/api/settings
```

curl saves the cookie as Secure. If it isn't sent back over plain `http://localhost`, use the browser or `/docs` instead.
