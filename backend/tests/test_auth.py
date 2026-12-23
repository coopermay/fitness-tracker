"""Logging in and out, and keeping each user's data separate."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import select

from app import approvals
from app.approvals import describe_device
from app.auth import SESSION_COOKIE, hash_password, verify_password
from app.main import app
from app.models import LoginSession
from app.users import STARTER_MUSCLE_GROUPS, add_starter_muscle_groups, create_user
from tests.conftest import approval_token

# --- Passwords -----------------------------------------------------------------


@pytest.mark.parametrize("password", ["", "mom", "a longer pass phrase"])
def test_password_hash_round_trip(password):
    stored = hash_password(password)
    assert password not in stored.split("$")[1:]
    assert verify_password(password, stored)
    assert not verify_password(password + "x", stored)


def test_same_password_hashes_differently_each_time():
    assert hash_password("mom") != hash_password("mom")


# --- Logging in ----------------------------------------------------------------


def login(client, username="", password=""):
    return client.post("/api/auth/login", json={"username": username, "password": password})


def test_owner_logs_in_with_blank_fields_after_approval(anonymous_client, outbox):
    response = login(anonymous_client)
    assert response.status_code == 202
    assert response.json() == {"username": "", "status": "pending"}

    me = anonymous_client.get("/api/auth/me")
    assert me.status_code == 403
    assert me.json()["detail"] == "Waiting for approval"
    assert anonymous_client.get("/api/settings").status_code == 401  # not usable yet

    anonymous_client.post(f"/api/auth/approvals/{approval_token(outbox[0])}", json={"approve": True})
    assert anonymous_client.get("/api/auth/me").json() == {"id": 1, "username": ""}
    assert anonymous_client.get("/api/settings").status_code == 200


@pytest.mark.parametrize(
    "username, password",
    [("", "x"), ("nobody", ""), ("mom", "")],
)
def test_wrong_credentials_are_401(anonymous_client, session, username, password):
    create_user(session, "mom", "mom")
    session.commit()
    response = anonymous_client.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 401
    assert response.json()["detail"] == "Wrong username or password"
    assert anonymous_client.get("/api/auth/me").status_code == 401


def test_username_ignores_case_and_spaces(anonymous_client, session):
    create_user(session, "mom", "mom")
    session.commit()
    response = anonymous_client.post("/api/auth/login", json={"username": " Mom ", "password": "mom"})
    assert response.status_code == 202
    assert response.json()["username"] == "mom"


def test_password_is_case_sensitive(anonymous_client, session):
    create_user(session, "mom", "mom")
    session.commit()
    response = anonymous_client.post("/api/auth/login", json={"username": "mom", "password": "Mom"})
    assert response.status_code == 401


def test_session_cookie_is_httponly_secure_and_only_its_hash_is_stored(anonymous_client, session):
    response = login(anonymous_client)
    cookie_header = response.headers["set-cookie"].lower()
    assert "httponly" in cookie_header and "secure" in cookie_header and "samesite=lax" in cookie_header

    token = anonymous_client.cookies[SESSION_COOKIE]
    stored = session.exec(select(LoginSession)).one()
    assert stored.token_hash != token
    assert len(stored.token_hash) == 64
    assert stored.approval_token_hash is not None and len(stored.approval_token_hash) == 64


# --- Needing a login -------------------------------------------------------------


@pytest.mark.parametrize(
    "path",
    [
        "/api/gyms",
        "/api/muscle-groups",
        "/api/lifts",
        "/api/machines",
        "/api/sets",
        "/api/settings",
        "/api/calendar",
        "/api/split",
        "/api/insights",
        "/api/today",
        "/api/body",
        "/api/body/standards",
        "/api/lifts/1/records",
    ],
)
def test_data_endpoints_need_a_login(anonymous_client, path):
    assert anonymous_client.get(path).status_code == 401


def test_writes_need_a_login(anonymous_client):
    assert anonymous_client.post("/api/muscle-groups", json={"name": "Chest"}).status_code == 401
    assert anonymous_client.patch("/api/settings", json={"default_unit": "kg"}).status_code == 401
    assert anonymous_client.delete("/api/sets/1").status_code == 401


def test_health_needs_no_login(anonymous_client):
    assert anonymous_client.get("/api/health").status_code == 200


def test_bogus_cookie_is_401(anonymous_client):
    anonymous_client.cookies.set(SESSION_COOKIE, "made-up")
    assert anonymous_client.get("/api/settings").status_code == 401


def test_expired_session_is_401(client, session):
    login = session.exec(select(LoginSession)).one()
    login.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    session.add(login)
    session.commit()
    assert client.get("/api/settings").status_code == 401


# --- Approving by email ------------------------------------------------------------


def test_wrong_password_sends_no_email(anonymous_client, outbox):
    login(anonymous_client, password="nope")
    assert outbox == []


def test_approval_email_says_who_which_device_and_has_the_link(anonymous_client, session, outbox, monkeypatch):
    monkeypatch.setenv("APP_URL", "https://homelab.example.ts.net/")
    create_user(session, "mom", "mom")
    session.commit()
    iphone = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1"
    anonymous_client.post(
        "/api/auth/login",
        json={"username": "mom", "password": "mom"},
        headers={"user-agent": iphone, "x-forwarded-for": "203.0.113.7, 172.18.0.1"},
    )
    [message] = outbox
    body = message.get_content()
    assert message["Subject"] == "Lift Tracker: approve a login for mom?"
    assert "Device: iPhone, Safari" in body
    assert "IP address: 203.0.113.7" in body
    assert f"https://homelab.example.ts.net/approve/{approval_token(message)}" in body


def test_owner_email_says_blank_username(anonymous_client, outbox):
    login(anonymous_client)
    assert outbox[0]["Subject"] == "Lift Tracker: approve a login for you (blank username)?"


def test_link_uses_app_url_not_the_request_host(anonymous_client, outbox):
    anonymous_client.post(
        "/api/auth/login", json={"username": "", "password": ""}, headers={"host": "evil.example"}
    )
    assert "evil.example" not in outbox[0].get_content()


def test_approval_page_shows_the_request(anonymous_client, outbox):
    login(anonymous_client)
    response = anonymous_client.get(f"/api/auth/approvals/{approval_token(outbox[0])}")
    assert response.status_code == 200
    data = response.json()
    assert data["username"] == "" and data["status"] == "pending"
    assert data["device"] == "Unknown device"  # TestClient's user agent


def test_approving_works_without_being_logged_in(anonymous_client, outbox):
    login(anonymous_client)
    token = approval_token(outbox[0])
    approver = TestClient(app, base_url="https://testserver")  # a different browser, no cookie
    response = approver.post(f"/api/auth/approvals/{token}", json={"approve": True})
    assert response.json()["status"] == "approved"
    assert anonymous_client.get("/api/auth/me").status_code == 200
    assert approver.get("/api/auth/me").status_code == 401  # approving doesn't log the approver in


def test_deny_deletes_the_login(anonymous_client, session, outbox):
    login(anonymous_client)
    token = approval_token(outbox[0])
    response = anonymous_client.post(f"/api/auth/approvals/{token}", json={"approve": False})
    assert response.json()["status"] == "denied"
    assert session.exec(select(LoginSession)).all() == []
    assert anonymous_client.get("/api/auth/me").status_code == 401
    assert anonymous_client.get(f"/api/auth/approvals/{token}").status_code == 404


def test_link_works_once(anonymous_client, outbox):
    login(anonymous_client)
    url = f"/api/auth/approvals/{approval_token(outbox[0])}"
    anonymous_client.post(url, json={"approve": True})
    again = anonymous_client.post(url, json={"approve": False})
    assert again.status_code == 409
    assert again.json()["detail"] == "This login is already approved."
    assert anonymous_client.get("/api/auth/me").status_code == 200


def test_expired_link_cant_approve_and_the_device_is_logged_out(anonymous_client, session, outbox):
    login(anonymous_client)
    stored = session.exec(select(LoginSession)).one()
    stored.approval_expires_at = datetime.now(UTC) - timedelta(seconds=1)
    session.add(stored)
    session.commit()

    url = f"/api/auth/approvals/{approval_token(outbox[0])}"
    assert anonymous_client.get(url).json()["status"] == "expired"
    assert anonymous_client.post(url, json={"approve": True}).status_code == 409
    assert anonymous_client.get("/api/auth/me").status_code == 401


def test_unknown_link_is_404(anonymous_client):
    assert anonymous_client.get("/api/auth/approvals/made-up").status_code == 404
    assert anonymous_client.post("/api/auth/approvals/made-up", json={"approve": True}).status_code == 404


def test_approval_emails_are_capped_per_hour(anonymous_client, outbox):
    for _ in range(approvals.MAX_APPROVAL_EMAILS_PER_HOUR):
        assert login(anonymous_client).status_code == 202
    response = login(anonymous_client)
    assert response.status_code == 429
    assert len(outbox) == approvals.MAX_APPROVAL_EMAILS_PER_HOUR


def test_email_cap_is_per_account(anonymous_client, session, outbox):
    """A bot filling up the blank owner login's allowance doesn't lock Mom out."""
    create_user(session, "mom", "mom")
    session.commit()
    for _ in range(approvals.MAX_APPROVAL_EMAILS_PER_HOUR):
        login(anonymous_client)
    assert login(anonymous_client).status_code == 429
    assert login(anonymous_client, "mom", "mom").status_code == 202


def test_failed_email_leaves_no_login(anonymous_client, session, monkeypatch):
    def broken(message):
        raise OSError("smtp down")

    monkeypatch.setattr(approvals, "send_email", broken)
    response = login(anonymous_client)
    assert response.status_code == 503
    assert session.exec(select(LoginSession)).all() == []


def test_cancelling_a_pending_login(anonymous_client, session):
    login(anonymous_client)
    assert anonymous_client.post("/api/auth/logout").status_code == 204
    assert session.exec(select(LoginSession)).all() == []


@pytest.mark.parametrize(
    "user_agent, expected",
    [
        ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1", "iPhone, Safari"),
        ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/131.0 Mobile/15E148 Safari/604.1", "iPhone, Chrome"),
        ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36", "Android phone, Chrome"),
        ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Safari/605.1.15", "Mac, Safari"),
        ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 Edg/131.0", "Windows PC, Edge"),
        ("curl/8.7.1", "Unknown device"),
        (None, "Unknown device"),
    ],
)
def test_describe_device(user_agent, expected):
    assert describe_device(user_agent) == expected


# --- Logging out ----------------------------------------------------------------


def test_logout_ends_the_session(client, session):
    response = client.post("/api/auth/logout")
    assert response.status_code == 204
    assert session.exec(select(LoginSession)).all() == []
    assert client.get("/api/settings").status_code == 401


def test_logout_when_logged_out_is_fine(anonymous_client):
    assert anonymous_client.post("/api/auth/logout").status_code == 204


def test_logout_only_ends_this_device(client, mom_client):
    client.post("/api/auth/logout")
    assert mom_client.get("/api/settings").status_code == 200


# --- Each user sees only their own data -----------------------------------------


@pytest.fixture
def owner_data(client) -> dict[str, int]:
    gym_id = client.get("/api/gyms").json()[0]["id"]
    chest = client.post("/api/muscle-groups", json={"name": "Chest"}).json()["id"]
    bench = client.post("/api/lifts", json={"name": "Bench", "muscle_group_id": chest}).json()["id"]
    barbell = client.post("/api/machines", json={"name": "Barbell", "gym_id": gym_id}).json()["id"]
    set_id = client.post(
        "/api/sets",
        json={
            "lift_id": bench, "machine_id": barbell, "weight_value": 185, "weight_unit": "lbs",
            "reps": 5, "performed_on": "2026-12-18",
        },
    ).json()["id"]
    client.put("/api/split", json={"days": [{"weekday": 0, "muscle_group_ids": [chest]}]})
    return {"gym": gym_id, "chest": chest, "bench": bench, "barbell": barbell, "set": set_id}


def test_other_users_lists_are_empty(owner_data, mom_client):
    assert mom_client.get("/api/muscle-groups").json() == []
    assert mom_client.get("/api/lifts").json() == []
    assert [m["name"] for m in mom_client.get("/api/machines").json()] == []
    assert mom_client.get("/api/sets").json() == []
    assert mom_client.get("/api/calendar").json() == []
    assert all(day["muscle_group_ids"] == [] for day in mom_client.get("/api/split").json()["days"])
    assert mom_client.get("/api/body").json()["relative_strength"] == []
    gyms = mom_client.get("/api/gyms").json()
    assert len(gyms) == 1 and gyms[0]["id"] != owner_data["gym"]


def test_other_users_items_are_404(owner_data, mom_client):
    mom_gym = mom_client.get("/api/gyms").json()[0]["id"]
    mom_chest = mom_client.post("/api/muscle-groups", json={"name": "Chest"}).json()["id"]
    mom_lift = mom_client.post("/api/lifts", json={"name": "Press", "muscle_group_id": mom_chest}).json()["id"]
    new_set = {"weight_value": 50, "weight_unit": "lbs", "reps": 8}

    attempts = [
        mom_client.get(f"/api/lifts/{owner_data['bench']}/records"),
        mom_client.patch(f"/api/lifts/{owner_data['bench']}", json={"name": "Mine"}),
        mom_client.patch(f"/api/lifts/{mom_lift}", json={"strength_machine_id": owner_data["barbell"]}),
        mom_client.patch(f"/api/muscle-groups/{owner_data['chest']}", json={"archived": True}),
        mom_client.patch(f"/api/machines/{owner_data['barbell']}", json={"name": "Mine"}),
        mom_client.post("/api/lifts", json={"name": "Fly", "muscle_group_id": owner_data["chest"]}),
        mom_client.post("/api/machines", json={"name": "Cable", "gym_id": owner_data["gym"]}),
        mom_client.post("/api/sets", json={**new_set, "lift_id": owner_data["bench"]}),
        mom_client.post("/api/sets", json={**new_set, "lift_id": mom_lift, "machine_id": owner_data["barbell"]}),
        mom_client.patch(f"/api/sets/{owner_data['set']}", json={"reps": 1}),
        mom_client.delete(f"/api/sets/{owner_data['set']}"),
        mom_client.put("/api/split", json={"days": [{"weekday": 0, "muscle_group_ids": [owner_data["chest"]]}]}),
    ]
    assert [r.status_code for r in attempts] == [404] * len(attempts)
    assert mom_gym != owner_data["gym"]


def test_owner_data_is_unchanged_by_the_other_user(owner_data, client, mom_client):
    mom_client.delete(f"/api/sets/{owner_data['set']}")
    mom_client.patch("/api/settings", json={"default_unit": "kg", "theme_accent": "pink"})
    mom_client.put("/api/split", json={"days": []})

    assert len(client.get("/api/sets").json()) == 1
    assert client.get("/api/settings").json()["default_unit"] == "lbs"
    assert mom_client.get("/api/settings").json()["theme_accent"] == "pink"
    split = client.get("/api/split").json()["days"]
    assert split[0]["muscle_group_ids"] == [owner_data["chest"]]


def test_both_users_can_use_the_same_names(client, mom_client):
    first = client.post("/api/muscle-groups", json={"name": "Chest"})
    second = mom_client.post("/api/muscle-groups", json={"name": "chest"})
    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] != second.json()["id"]


# --- Creating users ---------------------------------------------------------------


def test_new_username_is_trimmed(session):
    user = create_user(session, " mom ", "mom")
    session.commit()
    assert user.username == "mom"


def test_new_user_gets_every_starter_muscle_group(session):
    mom = create_user(session, "mom", "mom")
    assert add_starter_muscle_groups(session, mom.id) == STARTER_MUSCLE_GROUPS


def test_starter_groups_skip_names_the_user_already_has(client, session):
    client.post("/api/muscle-groups", json={"name": "chest"})  # any case
    back = client.post("/api/muscle-groups", json={"name": "Back"}).json()["id"]
    client.patch(f"/api/muscle-groups/{back}", json={"archived": True})
    client.post("/api/muscle-groups", json={"name": "Legs"})  # not a starter name: kept

    added = add_starter_muscle_groups(session, 1)  # the owner
    session.commit()

    assert "Chest" not in added and "Back" not in added
    groups = client.get("/api/muscle-groups?include_archived=true").json()
    names = [group["name"] for group in groups]
    assert names[:3] == ["chest", "Back", "Legs"]
    assert len(names) == 3 + len(STARTER_MUSCLE_GROUPS) - 2
    assert next(group for group in groups if group["name"] == "Back")["archived"]  # left archived
