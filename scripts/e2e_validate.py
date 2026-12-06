"""Live end-to-end validation of quickstart scenarios against a running API.

Run with the backend up on :8000 and the bootstrapped admin present:
    python scripts/e2e_validate.py
"""

import sys

import httpx

BASE = "http://localhost:8000"
ADMIN_EMAIL = "admin@ticket.local"
ADMIN_PASSWORD = "change-me-please"


def login(client: httpx.Client, email: str, password: str):
    r = client.post(f"{BASE}/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, f"login {email}: {r.status_code} {r.text}"


def main() -> int:
    ok = 0

    def check(name: str, cond: bool):
        nonlocal ok
        print(("PASS " if cond else "FAIL ") + name)
        if cond:
            ok += 1

    admin = httpx.Client()
    login(admin, ADMIN_EMAIL, ADMIN_PASSWORD)

    # Scenario 1: provisioning, no DB access.
    def get_or_create_team(name: str, description: str | None = None) -> dict:
        for t in admin.get(f"{BASE}/api/teams").json():
            if t["name"].lower() == name.lower():
                return t
        r = admin.post(f"{BASE}/api/teams", json={"name": name, "description": description})
        assert r.status_code == 201, r.text
        return r.json()

    already = len(admin.get(f"{BASE}/api/teams").json()) > 0
    php = get_or_create_team("PHP", "PHP team")
    support = get_or_create_team("Support")
    r = admin.post(f"{BASE}/api/teams", json={"name": "php"})
    check("duplicate team name 409", r.status_code == 409)

    def make_user(email, role, team_id):
        r = admin.post(
            f"{BASE}/api/users",
            json={"full_name": email.split("@")[0], "email": email,
                  "password": "long-enough-pass", "role": role, "team_id": team_id},
        )
        assert r.status_code == 201, f"create {email}: {r.status_code} {r.text}"
        return r.json()

    def get_or_create_user(email: str, role: str, team_id: int) -> dict:
        for u in admin.get(f"{BASE}/api/users").json():
            if u["email"] == email:
                return u
        return make_user(email, role, team_id)

    leader = get_or_create_user("lead@example.com", "team_leader", php["id"])
    m1 = get_or_create_user("m1@example.com", "team_member", php["id"])
    m2 = get_or_create_user("m2@example.com", "team_member", php["id"])
    m3 = get_or_create_user("m3@example.com", "team_member", php["id"])
    sup = get_or_create_user("sup@example.com", "team_member", support["id"])
    check("created leader + 3 members + support member", True)

    # Re-activate anyone deactivated by a previous run.
    for u in (leader, m1, m2, m3, sup):
        if not u["is_active"]:
            r = admin.patch(f"{BASE}/api/users/{u['id']}", json={"is_active": True})
            assert r.status_code == 200, r.text

    php_now = admin.get(f"{BASE}/api/teams/{php['id']}").json()
    if not any(l["id"] == leader["id"] for l in php_now["leaders"]):
        r = admin.post(f"{BASE}/api/teams/{php['id']}/leaders",
                       json={"user_id": leader["id"]})
        check("assign team leader", r.status_code == 200)
    else:
        check("assign team leader (already assigned)", True)

    # Scenario 2: server-side role enforcement.
    member = httpx.Client()
    login(member, "m1@example.com", "long-enough-pass")
    check("member cannot create team", member.post(f"{BASE}/api/teams", json={"name": "X"}).status_code == 403)
    check("member cannot list users", member.get(f"{BASE}/api/users").status_code == 403)

    lead = httpx.Client()
    login(lead, "lead@example.com", "long-enough-pass")
    r = lead.get(f"{BASE}/api/teams/{php['id']}/members")
    emails = {m["email"] for m in r.json()}
    check("leader reads own roster",
          r.status_code == 200
          and emails == {"lead@example.com", "m1@example.com", "m2@example.com", "m3@example.com"})
    r = lead.get(f"{BASE}/api/teams/{support['id']}/members")
    check("leader denied other roster", r.status_code == 403)
    r = lead.get(f"{BASE}/api/teams/led")
    check("leader led-teams list", r.status_code == 200 and len(r.json()) == 1)

    # Scenario 4: skill profile.
    sup_c = httpx.Client()
    login(sup_c, "sup@example.com", "long-enough-pass")
    profile = {"skills": ["Database", "QA"], "years_experience": 5, "bio": "Hi"}
    check("support member saves profile",
          sup_c.put(f"{BASE}/api/me/skill-profile", json=profile).status_code == 200)
    r = sup_c.get(f"{BASE}/api/me/skill-profile")
    check("profile round-trips", r.status_code == 200 and r.json()["skills"] == profile["skills"])
    check("non-support member denied profile",
          member.put(f"{BASE}/api/me/skill-profile", json=profile).status_code == 403)

    # Scenario 5: deactivation semantics.
    m2c = httpx.Client()
    login(m2c, "m2@example.com", "long-enough-pass")
    check("m2 session active before deactivation",
          m2c.get(f"{BASE}/api/auth/me").status_code == 200)
    r = admin.patch(f"{BASE}/api/users/{m2['id']}", json={"is_active": False})
    check("admin deactivates member", r.status_code == 200)
    check("member session dead (SC-005)",
          m2c.get(f"{BASE}/api/auth/me").status_code == 401)
    me = admin.get(f"{BASE}/api/auth/me").json()
    r = admin.patch(f"{BASE}/api/users/{me['id']}", json={"is_active": False})
    check("last admin cannot be deactivated (FR-010)", r.status_code == 422)

    # Locked-out member m3 after 5 failures.
    for _ in range(5):
        m3c = httpx.Client()
        m3c.post(f"{BASE}/api/auth/login", json={"email": "m3@example.com", "password": "wrong"})
    r = httpx.Client().post(f"{BASE}/api/auth/login",
                            json={"email": "m3@example.com", "password": "long-enough-pass"})
    check("login lockout after 5 failures (FR-020)", r.status_code == 429)

    print(f"\n{ok} checks passed")
    return 0 if ok == 16 else 1


if __name__ == "__main__":
    sys.exit(main())
