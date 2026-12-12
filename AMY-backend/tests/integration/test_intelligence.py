"""Group E research & intelligence: library, source quality, trend radar, competitor watch (mock)."""

from datetime import timedelta

from tests.conftest import onboard
from tests.helpers import run_command, wait_for_task


def _pro(account):
    account.post("/api/v1/billing/dev/set-plan", json={"plan": "pro"})


def _research(account, topic="AI in retail"):
    _, task = run_command(account, f"research {topic}")
    assert task["status"] == "COMPLETED", task
    return task["result"]["agents"]["research"]["research_id"]


def test_research_library_quality_and_reuse(account, make_account):
    onboard(account)
    _pro(account)
    first = _research(account, "AI in retail")
    second = _research(account, "warehouse robots")

    items = account.get("/api/v1/research").json()["data"]
    assert [i["id"] for i in items] == [second, first]  # newest first
    assert all(i["sources"] >= 1 and not i["saved"] for i in items)

    detail = account.get(f"/api/v1/research/{first}").json()["data"]
    assert "evidence" not in detail and detail["evidence_pages"] >= 1
    quality = detail["result"]["sources"][0]["quality"]
    assert quality["label"] == "low" and "Demo data (mock mode)" in quality["reasons"]

    saved = account.patch(f"/api/v1/research/{first}", json={"saved": True, "title": "  Retail AI  "}).json()
    assert saved["data"] == {"id": first, "saved": True, "title": "Retail AI"}
    assert [i["id"] for i in account.get("/api/v1/research?saved=true").json()["data"]] == [first]
    assert [i["id"] for i in account.get("/api/v1/research?q=robots").json()["data"]] == [second]

    # Write a post from the saved report: the post is linked to it.
    response = account.post("/api/v1/content/generate", json={"research_id": first})
    task = wait_for_task(account, response.json()["data"]["task_id"])
    post = account.get(f"/api/v1/content/{task['result']['agents']['content']['post_id']}").json()["data"]
    assert post["research_id"] == first
    assert next(i for i in account.get("/api/v1/research").json()["data"] if i["id"] == first)["posts"] == 1
    missing = account.post("/api/v1/content/generate", json={"research_id": "nope"})
    assert missing.status_code == 404

    stranger = make_account("library-stranger@other.test", "Other Co")
    assert stranger.get("/api/v1/research").json()["data"] == []
    assert stranger.get(f"/api/v1/research/{first}").status_code == 404
    assert stranger.patch(f"/api/v1/research/{first}", json={"saved": False}).status_code == 404
    assert stranger.delete(f"/api/v1/research/{first}").status_code == 404

    assert account.delete(f"/api/v1/research/{second}").status_code == 200
    assert account.get(f"/api/v1/research/{second}").status_code == 404


def test_trend_radar_ideas_point_to_real_results(account, make_account):
    onboard(account)
    _pro(account)
    response = account.post("/api/v1/research/trends")
    assert response.status_code == 200
    task = wait_for_task(account, response.json()["data"]["task_id"])
    assert task["status"] == "COMPLETED", task
    scan = account.get("/api/v1/research/trends").json()["data"][0]
    urls = {item["url"] for item in scan["items"]}
    assert scan["ideas"] and all(idea["source_url"] in urls for idea in scan["ideas"])
    assert all("quality" in item for item in scan["items"])
    assert scan["queries"][0] == "Data analytics software news"
    notes = account.get("/api/v1/notifications").json()["data"]["items"]
    assert notes[0]["type"] == "trend.ready"

    chat, chat_task = run_command(account, "Run the trend radar")
    assert chat["intent"] == "TREND_SCAN" and chat_task["status"] == "COMPLETED"

    stranger = make_account("trends-stranger@other.test", "Other Co")
    assert stranger.get("/api/v1/research/trends").json()["data"] == []


def test_competitor_watch_reports_only_new_items(account, make_account):
    onboard(account)
    _pro(account)
    assert account.post("/api/v1/competitors/watch/check").json()["error"]["code"] == "NO_WATCHES"
    bad = account.post("/api/v1/competitors/watch", json={"url": "ftp://rival.test/blog"})
    assert bad.status_code == 400
    watch = account.post("/api/v1/competitors/watch", json={"name": "Rival", "url": "rival.test/blog"}).json()
    watch = watch["data"]
    assert watch["url"] == "https://rival.test/blog" and watch["name"] == "Rival"
    dup = account.post("/api/v1/competitors/watch", json={"url": "https://rival.test/blog"})
    assert dup.json()["error"]["code"] == "DUPLICATE_WATCH"

    def check():
        started = account.post("/api/v1/competitors/watch/check").json()["data"]
        task = wait_for_task(account, started["task_id"])
        assert task["status"] == "COMPLETED", task
        return account.get("/api/v1/competitors/reports").json()["data"][0]

    first = check()
    assert first["watches"][0]["first_check"] and first["watches"][0]["new_items"] == []
    assert "First check" in first["summary"]
    second = check()
    new = second["watches"][0]["new_items"]
    assert len(new) == 1 and "post 4" in new[0]["title"]
    assert "1 new post" in second["summary"]
    listed = account.get("/api/v1/competitors/watch").json()["data"][0]
    assert listed["items"] == 3 and listed["last_checked_at"]

    stranger = make_account("watch-stranger@other.test", "Other Co")
    assert stranger.get("/api/v1/competitors/watch").json()["data"] == []
    assert stranger.get("/api/v1/competitors/reports").json()["data"] == []
    assert stranger.delete(f"/api/v1/competitors/watch/{watch['id']}").status_code == 404
    assert account.delete(f"/api/v1/competitors/watch/{watch['id']}").status_code == 200


def test_weekly_competitor_watch_as_recurring_task(account, client):
    from datetime import datetime

    from app.services.recurring_service import run_due

    onboard(account)
    _pro(account)
    account.post("/api/v1/competitors/watch", json={"name": "Rival", "url": "https://rival.test"})
    rule = account.post("/api/v1/recurring", json={
        "action": "competitor_watch", "frequency": "weekly", "weekday": 0, "time": "07:00",
    }).json()["data"]
    assert rule["intent"] == "COMPETITOR_WATCH"
    due = datetime.fromisoformat(rule["next_run_at"]) + timedelta(seconds=1)
    assert client.portal.call(run_due, due) == 1
    rule = account.get("/api/v1/recurring").json()["data"][0]
    assert wait_for_task(account, rule["last_task_id"])["status"] == "COMPLETED"
