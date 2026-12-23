"""GET /insights: plateau flags and sets per muscle group."""

import pytest

TODAY = "2026-10-01"  # the 3-week window is 2026-09-11 to 2026-10-01


@pytest.fixture
def ids(client, gym_id) -> dict[str, int]:
    chest = client.post("/api/muscle-groups", json={"name": "Chest"}).json()["id"]
    back = client.post("/api/muscle-groups", json={"name": "Back"}).json()["id"]

    def lift(name, group):
        return client.post("/api/lifts", json={"name": name, "muscle_group_id": group}).json()["id"]

    return {
        "chest": chest,
        "back": back,
        "bench": lift("Bench", chest),
        "fly": lift("Fly", chest),
        "row": lift("Row", back),
    }


def log_set(client, lift_id, weight, reps, performed_on):
    body = {"lift_id": lift_id, "weight_value": weight, "weight_unit": "lbs", "reps": reps,
            "performed_on": performed_on}
    assert client.post("/api/sets", json=body).status_code == 201


def get_insights(client):
    response = client.get(f"/api/insights?today={TODAY}")
    assert response.status_code == 200, response.text
    return response.json()


def test_lift_with_no_pr_in_last_3_weeks_is_plateaued(client, ids):
    log_set(client, ids["bench"], 185, 5, "2026-08-01")  # PR, but before the window
    log_set(client, ids["bench"], 185, 5, "2026-09-20")  # tie: not a PR
    log_set(client, ids["bench"], 185, 4, "2026-09-27")

    assert get_insights(client)["plateaued_lift_ids"] == [ids["bench"]]


def test_a_pr_in_the_window_clears_the_plateau(client, ids):
    log_set(client, ids["bench"], 185, 5, "2026-08-01")
    log_set(client, ids["bench"], 185, 6, "2026-09-20")  # beat 5: PR

    assert get_insights(client)["plateaued_lift_ids"] == []


def test_window_starts_20_days_before_today(client, ids):
    log_set(client, ids["bench"], 185, 5, "2026-08-01")
    log_set(client, ids["bench"], 185, 4, "2026-09-11")  # 20 days before: first day inside
    log_set(client, ids["fly"], 50, 10, "2026-08-01")
    log_set(client, ids["fly"], 50, 9, "2026-09-10")  # 21 days before: just outside

    assert get_insights(client)["plateaued_lift_ids"] == [ids["bench"]]


def test_lifts_never_trained_are_not_plateaued(client, ids):
    assert get_insights(client)["plateaued_lift_ids"] == []


# --- Sets per muscle group -------------------------------------------------
# With TODAY = Oct 1: the last 7 days are Sep 25 to Oct 1, the 7 before are Sep 18 to 24.


def test_sets_are_counted_per_muscle_group_in_both_weeks(client, ids):
    log_set(client, ids["bench"], 185, 5, "2026-10-01")  # today
    log_set(client, ids["fly"], 50, 10, "2026-09-25")  # first of the last 7 days; same group
    log_set(client, ids["bench"], 185, 5, "2026-09-24")  # last of the 7 before
    log_set(client, ids["bench"], 185, 5, "2026-09-18")  # first of the 7 before
    log_set(client, ids["row"], 100, 8, "2026-09-30")

    assert get_insights(client)["muscle_group_sets"] == [
        {"muscle_group_id": ids["chest"], "last_7_days": 2, "previous_7_days": 2},
        {"muscle_group_id": ids["back"], "last_7_days": 1, "previous_7_days": 0},
    ]


def test_sets_outside_the_two_weeks_or_undated_are_not_counted(client, ids):
    log_set(client, ids["bench"], 185, 5, "2026-09-17")  # 15 days back: too old
    log_set(client, ids["bench"], 185, 5, "2026-10-02")  # after today
    log_set(client, ids["bench"], 185, 5, None)  # no date

    assert get_insights(client)["muscle_group_sets"] == []


def test_sets_on_an_archived_lift_still_count(client, ids):
    log_set(client, ids["row"], 100, 8, "2026-09-30")
    assert client.patch(f"/api/lifts/{ids['row']}", json={"archived": True}).status_code == 200

    assert get_insights(client)["muscle_group_sets"] == [
        {"muscle_group_id": ids["back"], "last_7_days": 1, "previous_7_days": 0},
    ]


def test_groups_a_lift_also_works_get_half_a_set(client, ids):
    client.patch(f"/api/lifts/{ids['bench']}", json={"also_works_ids": [ids["back"]]})  # pretend
    log_set(client, ids["bench"], 185, 5, "2026-10-01")
    log_set(client, ids["bench"], 185, 5, "2026-09-30")
    log_set(client, ids["bench"], 185, 5, "2026-09-20")

    assert get_insights(client)["muscle_group_sets"] == [
        {"muscle_group_id": ids["chest"], "last_7_days": 2, "previous_7_days": 1},
        {"muscle_group_id": ids["back"], "last_7_days": 1, "previous_7_days": 0.5},
    ]
