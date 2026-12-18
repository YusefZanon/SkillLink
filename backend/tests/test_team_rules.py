"""The platform rules the team agreed on: approval, verification, deadlines, search and suspended clients."""
from datetime import date, timedelta

from sqlalchemy import text

from tests.conftest import create_job, make_admin, register


async def _listed(client, headers, **params) -> list[str]:
    return [j["id"] for j in (await client.get("/api/jobs", headers=headers, params=params)).json()["items"]]


async def test_new_jobs_wait_for_approval(client):
    admin = await make_admin(client)
    owner = await register(client, "client")
    other = await register(client, "client")
    freelancer = await register(client, "freelancer")
    job = await create_job(client, owner["headers"], approved=False)

    assert await _listed(client, freelancer["headers"]) == []
    for stranger in (freelancer, other):
        assert (await client.get(f"/api/jobs/{job['id']}", headers=stranger["headers"])).status_code == 404
    assert (await client.post(f"/api/jobs/{job['id']}/apply", headers=freelancer["headers"])).status_code == 400
    assert (await client.post(f"/api/saved-jobs/{job['id']}", headers=freelancer["headers"])).status_code == 404

    waiting = (await client.get("/api/admin/jobs", headers=admin["headers"])).json()
    assert [j["id"] for j in waiting["items"]] == [job["id"]]
    assert (await client.post(f"/api/admin/jobs/{job['id']}/approve", headers=owner["headers"])).status_code == 403
    approved = await client.post(f"/api/admin/jobs/{job['id']}/approve", headers=admin["headers"])
    assert approved.status_code == 200 and approved.json()["status"] == "open"
    assert (await client.post(f"/api/admin/jobs/{job['id']}/approve", headers=admin["headers"])).status_code == 400

    assert await _listed(client, freelancer["headers"]) == [job["id"]]
    notes = (await client.get("/api/notifications", headers=owner["headers"])).json()["items"]
    assert "Project approved" in [n["title"] for n in notes]


async def test_rejected_job_can_be_fixed_and_sent_again(client):
    admin = await make_admin(client)
    owner = await register(client, "client")
    job = await create_job(client, owner["headers"], approved=False)
    url = f"/api/admin/jobs/{job['id']}/reject"
    assert (await client.post(url, headers=admin["headers"], json={"reason": "    "})).status_code == 422
    rejected = await client.post(url, headers=admin["headers"], json={"reason": "Please describe the work."})
    assert rejected.status_code == 200

    mine = (await client.get(f"/api/jobs/{job['id']}", headers=owner["headers"])).json()
    assert (mine["status"], mine["reviewNote"]) == ("rejected", "Please describe the work.")
    edited = await client.put(f"/api/jobs/{job['id']}", headers=owner["headers"],
                              json={"description": "A much clearer description of the work."})
    assert (edited.json()["status"], edited.json()["reviewNote"]) == ("pending", "")


async def test_editing_the_text_of_an_open_job_needs_approval_again(client):
    owner = await register(client, "client")
    job = await create_job(client, owner["headers"])
    budget = await client.put(f"/api/jobs/{job['id']}", headers=owner["headers"], json={"budgetMax": 900})
    assert budget.json()["status"] == "open"
    title = await client.put(f"/api/jobs/{job['id']}", headers=owner["headers"], json={"title": "A different job"})
    assert title.json()["status"] == "pending"


async def test_rejecting_an_edited_job_refunds_its_applicants(client):
    admin = await make_admin(client)
    owner = await register(client, "client")
    freelancer = await register(client, "freelancer")
    job = await create_job(client, owner["headers"])
    await client.post(f"/api/jobs/{job['id']}/apply", headers=freelancer["headers"])
    await client.put(f"/api/jobs/{job['id']}", headers=owner["headers"], json={"title": "A different job"})
    await client.post(f"/api/admin/jobs/{job['id']}/reject", headers=admin["headers"], json={"reason": "Not a real job."})
    me = (await client.get("/api/auth/me", headers=freelancer["headers"])).json()
    assert me["tokenBalance"] == 40


async def test_job_cannot_be_edited_after_accepting(client):
    owner = await register(client, "client")
    freelancer = await register(client, "freelancer")
    job = await create_job(client, owner["headers"])
    application = (await client.post(f"/api/jobs/{job['id']}/apply", headers=freelancer["headers"])).json()
    await client.patch(f"/api/applications/{application['id']}/status", headers=owner["headers"],
                       json={"status": "accepted"})
    refused = await client.put(f"/api/jobs/{job['id']}", headers=owner["headers"], json={"budgetMax": 10})
    assert refused.status_code == 400


async def test_expired_jobs_stop_taking_applications(client, db_engine):
    owner = await register(client, "client")
    freelancer = await register(client, "freelancer")
    job = await create_job(client, owner["headers"], deadline=(date.today() + timedelta(days=3)).isoformat())
    past = await client.put(f"/api/jobs/{job['id']}", headers=owner["headers"], json={"deadline": "2020-01-01"})
    assert past.status_code == 422
    async with db_engine.begin() as conn:
        await conn.execute(text("UPDATE jobs SET deadline=:d WHERE id=:id"),
                           {"d": date.today() - timedelta(days=1), "id": job["id"]})
    assert await _listed(client, freelancer["headers"]) == []
    refused = await client.post(f"/api/jobs/{job['id']}/apply", headers=freelancer["headers"])
    assert refused.status_code == 400 and "deadline" in refused.json()["detail"]
    me = (await client.get("/api/auth/me", headers=freelancer["headers"])).json()
    assert me["tokenBalance"] == 40


async def test_jobs_of_suspended_clients_are_hidden(client):
    admin = await make_admin(client)
    owner = await register(client, "client")
    freelancer = await register(client, "freelancer")
    job = await create_job(client, owner["headers"])
    url = f"/api/admin/users/{owner['user']['id']}"
    await client.patch(url, headers=admin["headers"], json={"isActive": False})
    assert await _listed(client, freelancer["headers"]) == []
    assert (await client.post(f"/api/jobs/{job['id']}/apply", headers=freelancer["headers"])).status_code == 400
    await client.patch(url, headers=admin["headers"], json={"isActive": True})
    assert await _listed(client, freelancer["headers"]) == [job["id"]]


async def test_search_finds_company_client_and_skills(client):
    owner = await register(client, "client", name="Salma Adel")
    freelancer = await register(client, "freelancer")
    await client.put("/api/users/me/profile", headers=owner["headers"], json={"companyName": "Nile Works"})
    job = await create_job(client, owner["headers"], skills=["Webflow", "CSS"])
    for query in ("nile", "salma", "webflow", "dashboard"):
        assert await _listed(client, freelancer["headers"], q=query) == [job["id"]], query
    for query in ("nothing like this", "%", "_"):
        assert await _listed(client, freelancer["headers"], q=query) == [], query


async def test_admin_verifies_users(client):
    admin = await make_admin(client)
    owner = await register(client, "client")
    freelancer = await register(client, "freelancer")
    job = await create_job(client, owner["headers"])  # unverified users can post and apply
    assert job["clientVerified"] is False
    url = f"/api/admin/users/{owner['user']['id']}"
    assert (await client.patch(url, headers=owner["headers"], json={"isVerified": True})).status_code == 403
    done = await client.patch(url, headers=admin["headers"], json={"isVerified": True})
    assert done.status_code == 200 and done.json()["isVerified"] is True and done.json()["isActive"] is True
    seen = (await client.get(f"/api/jobs/{job['id']}", headers=freelancer["headers"])).json()
    assert seen["clientVerified"] is True
    notes = (await client.get("/api/notifications", headers=owner["headers"])).json()["items"]
    assert "Your account is verified" in [n["title"] for n in notes]
    found = (await client.get("/api/admin/users", headers=admin["headers"], params={"isVerified": "true"})).json()
    assert [u["id"] for u in found["items"]] == [owner["user"]["id"]]


async def test_blank_job_title_is_refused(client):
    owner = await register(client, "client")
    response = await client.post("/api/jobs", headers=owner["headers"], json={
        "title": "       ", "description": "A long enough description here.", "category": "Web Development",
        "budgetMin": 1, "budgetMax": 100})
    assert response.status_code == 422


async def test_rules_endpoint_matches_the_settings(client):
    rules = (await client.get("/api/rules")).json()
    assert (rules["welcomeBonus"], rules["applicationCost"], rules["assistantCost"]) == (40, 5, 5)
    assert "Web Development" in rules["categories"]
