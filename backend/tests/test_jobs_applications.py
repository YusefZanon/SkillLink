"""Step 4: jobs, applications, saved jobs, tokens and notifications."""
import asyncio

from sqlalchemy import text

from tests.conftest import create_job, register


async def test_client_job_crud_and_ownership(client):
    owner = await register(client, "client")
    other = await register(client, "client")
    job = await create_job(client, owner["headers"])
    assert job["status"] == "open"
    assert job["budgetLabel"] == "$300 - $600"

    updated = await client.put(f"/api/jobs/{job['id']}", headers=owner["headers"],
                               json={"title": "Build a React admin dashboard", "budgetMax": 1200})
    assert updated.status_code == 200
    assert updated.json()["title"] == "Build a React admin dashboard"
    assert updated.json()["tokensRequired"] == 5
    assert updated.json()["status"] == "pending"  # a new title must be approved again

    forbidden = await client.put(f"/api/jobs/{job['id']}", headers=other["headers"], json={"title": "Hacked title"})
    assert forbidden.status_code == 403
    forbidden_delete = await client.delete(f"/api/jobs/{job['id']}", headers=other["headers"])
    assert forbidden_delete.status_code == 403

    mine = await client.get("/api/jobs/mine", headers=owner["headers"])
    assert [j["id"] for j in mine.json()] == [job["id"]]

    deleted = await client.delete(f"/api/jobs/{job['id']}", headers=owner["headers"])
    assert deleted.status_code == 200
    gone = await client.get(f"/api/jobs/{job['id']}", headers=owner["headers"])
    assert gone.status_code == 404


async def test_job_validation(client):
    owner = await register(client, "client")
    bad_budget = await client.post("/api/jobs", headers=owner["headers"], json={
        "title": "Valid title", "description": "A long enough description here.", "category": "Web Development",
        "budgetMin": 500, "budgetMax": 100})
    assert bad_budget.status_code == 422
    bad_category = await client.post("/api/jobs", headers=owner["headers"], json={
        "title": "Valid title", "description": "A long enough description here.", "category": "Cooking",
        "budgetMin": 1, "budgetMax": 100})
    assert bad_category.status_code == 422


async def test_every_application_costs_the_same(client):
    owner = await register(client, "client")
    small = await create_job(client, owner["headers"], budgetMin=50, budgetMax=300)
    large = await create_job(client, owner["headers"], budgetMin=500, budgetMax=5000)
    assert (small["tokensRequired"], large["tokensRequired"]) == (5, 5)


async def test_job_filters_sort_and_paging(client):
    owner = await register(client, "client")
    freelancer = await register(client, "freelancer")
    await create_job(client, owner["headers"], title="React developer needed", budgetMax=400)
    await create_job(client, owner["headers"], title="Figma mobile design", category="UI/UX Design",
                     workType="Hybrid", budgetMax=900, skills=["Figma"])
    await create_job(client, owner["headers"], title="Hourly JavaScript help", paymentType="hourly",
                     budgetMin=20, budgetMax=30)

    async def ids(**params):
        response = await client.get("/api/jobs", headers=freelancer["headers"], params=params)
        assert response.status_code == 200, response.text
        return response.json()

    assert (await ids(q="figma"))["total"] == 1
    assert (await ids(category="UI/UX Design"))["items"][0]["title"] == "Figma mobile design"
    assert (await ids(workType="Hybrid"))["total"] == 1
    assert (await ids(paymentType="hourly"))["items"][0]["budgetLabel"] == "$20 - $30 / hr"
    by_budget = await ids(sort="budget_high")
    assert by_budget["items"][0]["title"] == "Figma mobile design"
    page = await ids(pageSize=2, page=2)
    assert page["total"] == 3 and len(page["items"]) == 1


async def test_apply_flow_tokens_notifications(client):
    owner = await register(client, "client")
    freelancer = await register(client, "freelancer", name="Ali Hassan")
    job = await create_job(client, owner["headers"])  # costs 5 tokens

    response = await client.post(f"/api/jobs/{job['id']}/apply", headers=freelancer["headers"],
                                 json={"coverLetter": "I can do this."})
    assert response.status_code == 201, response.text
    application = response.json()
    assert application["status"] == "under_review"
    assert application["tokensSpent"] == 5

    me = (await client.get("/api/auth/me", headers=freelancer["headers"])).json()
    assert me["tokenBalance"] == 35
    transactions = (await client.get("/api/tokens/transactions", headers=freelancer["headers"])).json()["items"]
    assert transactions[0]["type"] == "spent" and transactions[0]["amount"] == -5

    client_notes = (await client.get("/api/notifications", headers=owner["headers"])).json()
    assert any(n["title"] == "New application" for n in client_notes["items"])
    activities = (await client.get("/api/activities", headers=freelancer["headers"])).json()
    assert activities[0]["title"] == "Application submitted"

    job_view = (await client.get(f"/api/jobs/{job['id']}", headers=freelancer["headers"])).json()
    assert job_view["myApplicationStatus"] == "under_review"
    assert job_view["applicantsCount"] == 1

    duplicate = await client.post(f"/api/jobs/{job['id']}/apply", headers=freelancer["headers"])
    assert duplicate.status_code == 409


async def test_apply_not_enough_tokens(client, db_engine):
    owner = await register(client, "client")
    freelancer = await register(client, "freelancer", email="poor@example.com")
    job = await create_job(client, owner["headers"], budgetMax=2000)
    async with db_engine.begin() as conn:
        await conn.execute(text("UPDATE users SET token_balance=4 WHERE email='poor@example.com'"))
    response = await client.post(f"/api/jobs/{job['id']}/apply", headers=freelancer["headers"])
    assert response.status_code == 402
    me = (await client.get("/api/auth/me", headers=freelancer["headers"])).json()
    assert me["tokenBalance"] == 4
    apps = (await client.get("/api/applications/mine", headers=freelancer["headers"])).json()
    assert apps == []


async def test_concurrent_applications_never_overspend(client, db_engine):
    owner = await register(client, "client")
    freelancer = await register(client, "freelancer", email="race@example.com")
    jobs = [await create_job(client, owner["headers"], title=f"Concurrent job {i}") for i in range(5)]  # 5 each
    async with db_engine.begin() as conn:
        await conn.execute(text("UPDATE users SET token_balance=12 WHERE email='race@example.com'"))

    results = await asyncio.gather(*[
        client.post(f"/api/jobs/{job['id']}/apply", headers=freelancer["headers"]) for job in jobs
    ])
    codes = sorted(r.status_code for r in results)
    assert codes == [201, 201, 402, 402, 402], codes

    async with db_engine.connect() as conn:
        balance = await conn.scalar(text("SELECT token_balance FROM users WHERE email='race@example.com'"))
        count = await conn.scalar(text("SELECT count(*) FROM applications"))
        ledger = await conn.scalar(text(
            "SELECT sum(amount) FROM token_transactions t JOIN users u ON u.id=t.user_id "
            "WHERE u.email='race@example.com' AND t.type='spent'"))
    assert balance == 2
    assert count == 2
    assert ledger == -10


async def test_withdraw_refund_rules(client):
    owner = await register(client, "client")
    freelancer = await register(client, "freelancer")
    job_a = await create_job(client, owner["headers"], title="Job number A")
    job_b = await create_job(client, owner["headers"], title="Job number B")
    app_a = (await client.post(f"/api/jobs/{job_a['id']}/apply", headers=freelancer["headers"])).json()
    app_b = (await client.post(f"/api/jobs/{job_b['id']}/apply", headers=freelancer["headers"])).json()

    withdrawn = await client.post(f"/api/applications/{app_a['id']}/withdraw", headers=freelancer["headers"])
    assert withdrawn.status_code == 200
    assert withdrawn.json()["status"] == "withdrawn"
    me = (await client.get("/api/auth/me", headers=freelancer["headers"])).json()
    assert me["tokenBalance"] == 35  # 40 - 5 - 5 + 5

    await client.patch(f"/api/applications/{app_b['id']}/status", headers=owner["headers"],
                       json={"status": "shortlisted"})
    refused = await client.post(f"/api/applications/{app_b['id']}/withdraw", headers=freelancer["headers"])
    assert refused.status_code == 400


async def test_status_transitions(client):
    owner = await register(client, "client")
    other_client = await register(client, "client")
    f1 = await register(client, "freelancer")
    f2 = await register(client, "freelancer")
    job = await create_job(client, owner["headers"])
    a1 = (await client.post(f"/api/jobs/{job['id']}/apply", headers=f1["headers"])).json()
    a2 = (await client.post(f"/api/jobs/{job['id']}/apply", headers=f2["headers"])).json()

    async def set_status(app_id, value, headers=owner["headers"]):
        return await client.patch(f"/api/applications/{app_id}/status", headers=headers, json={"status": value})

    assert (await set_status(a1["id"], "shortlisted", other_client["headers"])).status_code == 403
    assert (await set_status(a1["id"], "shortlisted")).status_code == 200
    assert (await set_status(a1["id"], "accepted")).status_code == 200
    assert (await set_status(a1["id"], "rejected")).status_code == 400  # accepted is final

    job_now = (await client.get(f"/api/jobs/{job['id']}", headers=owner["headers"])).json()
    assert job_now["status"] == "in_progress"
    # Accepting one applicant cancels the others.
    mine = (await client.get("/api/applications/mine", headers=f2["headers"])).json()
    assert [a["status"] for a in mine] == ["cancelled"]
    notes2 = (await client.get("/api/notifications", headers=f2["headers"])).json()["items"]
    assert "Application cancelled" in [n["title"] for n in notes2]
    assert (await set_status(a2["id"], "accepted")).status_code == 400

    notes = (await client.get("/api/notifications", headers=f1["headers"])).json()["items"]
    titles = [n["title"] for n in notes]
    assert "You've been shortlisted" in titles and "Application accepted" in titles
    # Like a rejection, it does not refund.
    me2 = (await client.get("/api/auth/me", headers=f2["headers"])).json()
    assert me2["tokenBalance"] == 35

    completed = await client.post(f"/api/jobs/{job['id']}/complete", headers=owner["headers"])
    assert completed.status_code == 200 and completed.json()["status"] == "completed"

    applicants = (await client.get(f"/api/jobs/{job['id']}/applications", headers=owner["headers"])).json()
    assert {a["freelancer"]["id"] for a in applicants} == {f1["user"]["id"], f2["user"]["id"]}


async def test_closing_job_refunds_pending(client):
    owner = await register(client, "client")
    freelancer = await register(client, "freelancer")
    job = await create_job(client, owner["headers"])
    await client.post(f"/api/jobs/{job['id']}/apply", headers=freelancer["headers"])
    closed = await client.delete(f"/api/jobs/{job['id']}", headers=owner["headers"])
    assert closed.status_code == 200
    assert "1 pending" in closed.json()["message"]
    me = (await client.get("/api/auth/me", headers=freelancer["headers"])).json()
    assert me["tokenBalance"] == 40
    apply_closed = await client.post(f"/api/jobs/{job['id']}/apply", headers=freelancer["headers"])
    assert apply_closed.status_code in (400, 409)


async def test_saved_jobs_idempotent(client):
    owner = await register(client, "client")
    freelancer = await register(client, "freelancer")
    job = await create_job(client, owner["headers"])
    for _ in range(2):
        response = await client.post(f"/api/saved-jobs/{job['id']}", headers=freelancer["headers"])
        assert response.status_code == 200 and response.json()["isSaved"] is True
    saved = (await client.get("/api/saved-jobs", headers=freelancer["headers"])).json()
    assert len(saved) == 1
    for _ in range(2):
        response = await client.delete(f"/api/saved-jobs/{job['id']}", headers=freelancer["headers"])
        assert response.status_code == 200 and response.json()["isSaved"] is False
    assert (await client.get("/api/saved-jobs", headers=freelancer["headers"])).json() == []


async def test_demo_purchase(client):
    account = await register(client, "freelancer")
    packages = (await client.get("/api/tokens/packages", headers=account["headers"])).json()
    response = await client.post("/api/tokens/purchase", headers=account["headers"],
                                 json={"packageId": packages[0]["id"]})
    assert response.status_code == 200
    assert response.json()["balance"] == 40 + packages[0]["tokens"]
    tx = (await client.get("/api/tokens/transactions", headers=account["headers"])).json()["items"][0]
    assert tx["type"] == "purchase"
    bad = await client.post("/api/tokens/purchase", headers=account["headers"], json={"packageId": "nope"})
    assert bad.status_code == 404


async def test_notifications_read(client):
    account = await register(client, "freelancer")
    await client.post("/api/tokens/purchase", headers=account["headers"], json={"packageId": "starter"})
    listing = (await client.get("/api/notifications", headers=account["headers"])).json()
    assert listing["unreadCount"] == 2
    first_id = listing["items"][0]["id"]
    after_one = (await client.post(f"/api/notifications/{first_id}/read", headers=account["headers"])).json()
    assert after_one["unreadCount"] == 1
    after_all = (await client.post("/api/notifications/read-all", headers=account["headers"])).json()
    assert after_all["unreadCount"] == 0


async def test_dashboards(client):
    owner = await register(client, "client")
    freelancer = await register(client, "freelancer")
    await client.put("/api/users/me/profile", headers=freelancer["headers"], json={"skills": ["Figma"]})
    await create_job(client, owner["headers"], title="React only job")
    figma = await create_job(client, owner["headers"], title="Figma design job", skills=["Figma"])
    dash = (await client.get("/api/dashboard/freelancer", headers=freelancer["headers"])).json()
    assert dash["recommendedJobs"][0]["id"] == figma["id"]
    await client.post(f"/api/jobs/{figma['id']}/apply", headers=freelancer["headers"])
    stats = (await client.get("/api/dashboard/client", headers=owner["headers"])).json()
    assert stats["totalProjects"] == 2 and stats["totalProposals"] == 1 and stats["pendingProposals"] == 1
