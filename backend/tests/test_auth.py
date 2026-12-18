"""Step 3: authentication and users."""
import asyncio

from sqlalchemy import text

from tests.conftest import register


async def test_register_freelancer_gets_bonus(client):
    account = await register(client, "freelancer")
    assert account["user"]["tokenBalance"] == 40
    assert account["user"]["role"] == "freelancer"
    response = await client.get("/api/tokens/transactions", headers=account["headers"])
    items = response.json()["items"]
    assert [(t["type"], t["amount"]) for t in items] == [("bonus", 40)]


async def test_duplicate_email_conflict(client):
    await register(client, email="dup@example.com")
    response = await client.post("/api/auth/register", json={
        "fullName": "Other", "email": "DUP@example.com", "password": "Passw0rd!", "role": "client"})
    assert response.status_code == 409


async def test_weak_password_and_bad_email_rejected(client):
    weak = await client.post("/api/auth/register", json={
        "fullName": "Weak", "email": "weak@example.com", "password": "short", "role": "client"})
    assert weak.status_code == 422
    assert "Password" in weak.json()["detail"]
    letters_only = await client.post("/api/auth/register", json={
        "fullName": "Weak", "email": "weak@example.com", "password": "abcdefghij", "role": "client"})
    assert letters_only.status_code == 422
    bad_email = await client.post("/api/auth/register", json={
        "fullName": "Bad", "email": "not-an-email", "password": "Passw0rd!", "role": "client"})
    assert bad_email.status_code == 422
    admin_role = await client.post("/api/auth/register", json={
        "fullName": "Sneaky", "email": "admin2@example.com", "password": "Passw0rd!", "role": "admin"})
    assert admin_role.status_code == 422


async def test_login_success_and_failure(client):
    account = await register(client, email="login@example.com")
    client.cookies.clear()
    ok = await client.post("/api/auth/login", json={"email": "login@example.com", "password": account["password"]})
    assert ok.status_code == 200
    assert ok.json()["accessToken"]
    assert "sl_refresh" in ok.cookies
    bad = await client.post("/api/auth/login", json={"email": "login@example.com", "password": "Wrong123"})
    assert bad.status_code == 401


async def test_remember_me_controls_cookie_lifetime(client):
    account = await register(client, email="remember@example.com")
    client.cookies.clear()
    remembered = await client.post("/api/auth/login", json={"email": account["email"], "password": account["password"]})
    assert "max-age" in remembered.headers["set-cookie"].lower()
    session_only = await client.post("/api/auth/login", json={
        "email": account["email"], "password": account["password"], "rememberMe": False})
    assert "max-age" not in session_only.headers["set-cookie"].lower()
    # Refreshing keeps it a session cookie.
    refreshed = await client.post("/api/auth/refresh")
    assert refreshed.status_code == 200
    assert "max-age" not in refreshed.headers["set-cookie"].lower()


async def test_refresh_rotates_and_logout_revokes(client):
    await register(client)
    old_cookie = client.cookies.get("sl_refresh")
    first = await client.post("/api/auth/refresh")
    assert first.status_code == 200
    assert first.json()["accessToken"]
    new_cookie = client.cookies.get("sl_refresh")
    assert new_cookie and new_cookie != old_cookie

    # The old refresh token cannot be reused.
    client.cookies.set("sl_refresh", old_cookie, path="/api/auth")
    reused = await client.post("/api/auth/refresh")
    assert reused.status_code == 401

    client.cookies.clear()
    client.cookies.set("sl_refresh", new_cookie, path="/api/auth")
    logout = await client.post("/api/auth/logout")
    assert logout.status_code == 200
    client.cookies.set("sl_refresh", new_cookie, path="/api/auth")
    after = await client.post("/api/auth/refresh")
    assert after.status_code == 401


async def test_suspended_user_blocked(client, db_engine):
    account = await register(client, email="sus@example.com")
    async with db_engine.begin() as conn:
        await conn.execute(text("UPDATE users SET is_active=false WHERE email='sus@example.com'"))
    me = await client.get("/api/auth/me", headers=account["headers"])
    assert me.status_code == 401
    login = await client.post("/api/auth/login", json={"email": "sus@example.com", "password": account["password"]})
    assert login.status_code == 403


async def test_role_protection(client):
    freelancer = await register(client, "freelancer")
    response = await client.get("/api/jobs/mine", headers=freelancer["headers"])
    assert response.status_code == 403
    unauthenticated = await client.get("/api/auth/me")
    assert unauthenticated.status_code == 401


async def test_change_password(client):
    account = await register(client, email="pw@example.com")
    wrong = await client.post("/api/auth/change-password", headers=account["headers"],
                              json={"currentPassword": "Nope1234", "newPassword": "NewPassw0rd"})
    assert wrong.status_code == 400
    ok = await client.post("/api/auth/change-password", headers=account["headers"],
                           json={"currentPassword": account["password"], "newPassword": "NewPassw0rd"})
    assert ok.status_code == 200
    old = await client.post("/api/auth/login", json={"email": "pw@example.com", "password": account["password"]})
    assert old.status_code == 401
    new = await client.post("/api/auth/login", json={"email": "pw@example.com", "password": "NewPassw0rd"})
    assert new.status_code == 200


async def test_profile_update_and_completion(client):
    account = await register(client, "freelancer", name="Mona Said")
    assert account["user"]["avatar"] == "MS"
    response = await client.put("/api/users/me/profile", headers=account["headers"], json={
        "title": "Frontend Developer", "location": "Cairo", "hourlyRate": 20,
        "bio": "I build fast and accessible React applications for startups.",
        "skills": ["React", "react", "CSS", "TypeScript"],
    })
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["skills"] == ["CSS", "React", "TypeScript"]
    assert body["profileCompletion"] == 100

    client_account = await register(client, "client")
    public = await client.get(f"/api/users/{account['user']['id']}", headers=client_account["headers"])
    assert public.status_code == 200
    assert public.json()["title"] == "Frontend Developer"
    assert "email" not in public.json()


async def test_login_attempts_are_limited(client):
    account = await register(client, email="guess@example.com")
    await register(client, email="other@example.com")
    wrong = {"email": "guess@example.com", "password": "Wrong1234"}
    codes = [(await client.post("/api/auth/login", json=wrong)).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]
    # Even the right password has to wait, but other accounts are not affected.
    right = {"email": "guess@example.com", "password": account["password"]}
    blocked = await client.post("/api/auth/login", json=right)
    assert blocked.status_code == 429 and blocked.headers["retry-after"]
    other = {"email": "other@example.com", "password": account["password"]}
    assert (await client.post("/api/auth/login", json=other)).status_code == 200


async def test_successful_login_clears_failed_attempts(client):
    account = await register(client, email="typo@example.com")
    for _ in range(3):
        for _ in range(4):
            await client.post("/api/auth/login", json={"email": "typo@example.com", "password": "Wrong1234"})
        ok = await client.post("/api/auth/login", json={"email": "typo@example.com", "password": account["password"]})
        assert ok.status_code == 200


async def test_changing_password_logs_out_other_devices(client):
    account = await register(client, email="two@example.com")
    other_device_cookie = client.cookies.get("sl_refresh")
    client.cookies.clear()
    login = await client.post("/api/auth/login", json={"email": "two@example.com", "password": account["password"]})
    here = {"Authorization": f"Bearer {login.json()['accessToken']}"}

    changed = await client.post("/api/auth/change-password", headers=here,
                                json={"currentPassword": account["password"], "newPassword": "NewPassw0rd"})
    assert changed.status_code == 200, changed.text
    # The other device: its access token and its refresh cookie both stop working.
    assert (await client.get("/api/auth/me", headers=account["headers"])).status_code == 401
    # This device continues with the token and cookie from the response.
    fresh = {"Authorization": f"Bearer {changed.json()['accessToken']}"}
    assert (await client.get("/api/auth/me", headers=fresh)).status_code == 200
    assert (await client.post("/api/auth/refresh")).status_code == 200
    client.cookies.clear()
    client.cookies.set("sl_refresh", other_device_cookie, path="/api/auth")
    assert (await client.post("/api/auth/refresh")).status_code == 401


async def test_dead_cookie_is_removed(client):
    client.cookies.set("sl_refresh", "not-a-token", path="/api/auth")
    response = await client.post("/api/auth/refresh")
    assert response.status_code == 401
    assert 'sl_refresh=""' in response.headers["set-cookie"]


async def test_simultaneous_registration_with_one_email(client):
    body = {"fullName": "Twin User", "email": "twin@example.com", "password": "Passw0rd!", "role": "client"}
    results = await asyncio.gather(*[client.post("/api/auth/register", json=body) for _ in range(3)])
    assert sorted(r.status_code for r in results) == [201, 409, 409]


async def test_name_of_spaces_is_refused(client):
    account = await register(client)
    response = await client.put("/api/users/me/profile", headers=account["headers"], json={"fullName": "     "})
    assert response.status_code == 422
