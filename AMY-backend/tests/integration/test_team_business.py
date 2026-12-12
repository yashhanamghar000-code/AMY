"""Group G: comments, brands, client approval links, monthly usage (incl. GPU time)."""

import asyncio
import time

from app.ai.gpu_manager import get_gpu_manager
from app.core.tenancy import tenant
from tests.conftest import CLIENT_HEADER, onboard
from tests.helpers import run_command, wait_for_task
from tests.integration.test_multi_tenant import _join


def _pro(account):
    account.post("/api/v1/billing/dev/set-plan", json={"plan": "pro"})


def _post(account, topic="inventory planning"):
    _, task = run_command(account, f"Write a LinkedIn post about {topic}")
    return task["result"]["agents"]["content"]["post_id"]


def test_comments_on_drafts(account, make_account):
    onboard(account)
    _pro(account)
    post_id = _post(account)
    editor = _join(make_account, account, "ed@acme.test", "editor")
    viewer = _join(make_account, account, "vi@acme.test", "viewer")

    first = viewer.post(f"/api/v1/content/{post_id}/comments", json={"text": "  Shorter hook please  "})
    assert first.status_code == 200, first.text
    comment = first.json()["data"]
    assert (
        comment["text"] == "Shorter hook please" and comment["source"] == "team" and not comment["resolved"]
    )
    editor.post(f"/api/v1/content/{post_id}/comments", json={"text": "Done."})
    items = account.get(f"/api/v1/content/{post_id}/comments").json()["data"]
    assert [c["text"] for c in items] == ["Shorter hook please", "Done."]
    notes = account.get("/api/v1/notifications").json()["data"]["items"]
    assert notes[0]["type"] == "comment.added" and notes[0]["link"] == f"/posts?post={post_id}"

    assert (
        viewer.post(f"/api/v1/content/{post_id}/comments/{comment['id']}/resolve", json={}).status_code == 403
    )
    resolved = editor.post(
        f"/api/v1/content/{post_id}/comments/{comment['id']}/resolve", json={"resolved": True}
    )
    assert resolved.json()["data"]["resolved"] is True
    # Only the author or an admin deletes.
    assert editor.delete(f"/api/v1/content/{post_id}/comments/{comment['id']}").status_code == 403
    assert viewer.delete(f"/api/v1/content/{post_id}/comments/{comment['id']}").status_code == 200
    assert account.post(f"/api/v1/content/{post_id}/comments", json={"text": ""}).status_code == 422

    stranger = make_account("comments-stranger@other.test", "Other Co")
    assert stranger.get(f"/api/v1/content/{post_id}/comments").status_code == 404
    assert stranger.post(f"/api/v1/content/{post_id}/comments", json={"text": "hi"}).status_code == 404

    account.delete(f"/api/v1/content/{post_id}")
    assert client_comments(account) == []


def client_comments(account):
    from app.repositories import get_store

    async def load():
        with tenant(account.workspace_id):
            return await get_store().list_comments()

    return account.client.portal.call(load)


def test_brands_override_profile_for_agents(account, make_account):
    onboard(account)
    _pro(account)
    viewer = _join(make_account, account, "vi@acme.test", "viewer")
    assert viewer.post("/api/v1/brands", json={"name": "Kids Line"}).status_code == 403
    created = account.post(
        "/api/v1/brands",
        json={
            "name": "Kids Line",
            "profile": {
                "company_name": "Acme Kids",
                "brand_colors": ["#FF0000", "not-a-colour"],
                "brand_voice": "Playful",
                "unknown_field": "x",
                "industry": "",
            },
        },
    )
    assert created.status_code == 200, created.text
    brand = created.json()["data"]
    assert brand["profile"] == {
        "company_name": "Acme Kids",
        "brand_colors": ["#ff0000"],
        "brand_voice": "Playful",
    }
    assert (
        account.post("/api/v1/brands", json={"name": "kids line"}).json()["error"]["code"]
        == "DUPLICATE_BRAND"
    )

    headers = {**account.headers(), "X-AMY-Brand": brand["id"]}
    merged = account.client.get("/api/v1/memory/company", headers=headers).json()["data"]
    assert merged["company_name"] == "Acme Kids" and merged["industry"] == "Data analytics software"
    unknown = account.client.get(
        "/api/v1/memory/company", headers={**account.headers(), "X-AMY-Brand": "nope"}
    )
    assert unknown.json()["data"]["company_name"] == "Acme Analytics"
    response = account.client.post(
        "/api/v1/content/generate", json={"topic": "toy inventory"}, headers=headers
    )
    task_id = response.json()["data"]["task_id"]
    task = wait_for_task(account, task_id)
    assert task["brand_id"] == brand["id"]
    post = account.get(f"/api/v1/content/{task['result']['agents']['content']['post_id']}").json()["data"]
    assert post["brand_id"] == brand["id"] and "Acme Kids" in post["title"]
    # The workspace profile itself is unchanged.
    raw = account.client.get("/api/v1/workspaces/current/profile", headers=headers).json()["data"]["profile"]
    assert raw["company_name"] == "Acme Analytics"
    plain = _post(account, "pricing")
    assert [p["id"] for p in account.get(f"/api/v1/content?brand={brand['id']}").json()["data"]] == [
        post["id"]
    ]
    assert plain in [p["id"] for p in account.get("/api/v1/content?brand=").json()["data"]]

    # Recurring rules remember the brand.
    rule = account.client.post(
        "/api/v1/recurring", json={"command": "research toy trends", "time": "08:00"}, headers=headers
    ).json()["data"]
    assert rule["brand_id"] == brand["id"]

    # Another workspace cannot use this brand id (ignored).
    stranger = make_account("brand-stranger@other.test", "Other Co")
    onboard(stranger)
    other = stranger.client.post(
        "/api/v1/content/generate",
        json={"topic": "x"},
        headers={**stranger.headers(), "X-AMY-Brand": brand["id"]},
    )
    other_task = wait_for_task(stranger, other.json()["data"]["task_id"])
    assert other_task.get("brand_id") is None
    assert stranger.get("/api/v1/brands").json()["data"] == []
    assert stranger.delete(f"/api/v1/brands/{brand['id']}").status_code == 404
    renamed = account.patch(
        f"/api/v1/brands/{brand['id']}", json={"name": "Kids", "profile": {"brand_voice": "Fun"}}
    )
    assert renamed.json()["data"]["profile"] == {"brand_voice": "Fun"}
    assert account.delete(f"/api/v1/brands/{brand['id']}").status_code == 200


def test_client_approval_link(account, client, make_account):
    onboard(account)
    _pro(account)
    post_id = _post(account)
    editor = _join(make_account, account, "ed@acme.test", "editor")
    assert editor.post(f"/api/v1/content/{post_id}/approval-links", json={}).status_code == 403
    created = account.post(f"/api/v1/content/{post_id}/approval-links", json={"days": 3}).json()["data"]
    token = created["path"].removeprefix("/approve/")
    assert account.get(f"/api/v1/content/{post_id}").json()["data"]["status"] == "REVIEW"
    assert "secret_hash" not in str(account.get(f"/api/v1/content/{post_id}/approval-links").json())

    public = client.get(f"/api/v1/public/approvals/{token}")  # no session
    assert public.status_code == 200, public.text
    view = public.json()["data"]
    assert view["company"] == "Acme Analytics" and view["can_decide"] and view["post"]["body"]
    assert "id" not in view["post"] and "workspace_id" not in str(view)
    assert client.get(f"/api/v1/public/approvals/{token}/poster").status_code == 404
    account.post("/api/v1/creative/posters", json={"post_id": post_id, "template": "quote"})
    poster = client.get(f"/api/v1/public/approvals/{token}/poster")
    assert poster.status_code == 200 and poster.headers["content-type"] == "image/jpeg"
    assert client.get(f"/api/v1/public/approvals/{token}").json()["data"]["has_poster"] is True
    link_id = token.split(".")[0]
    assert client.get(f"/api/v1/public/approvals/{link_id}.wrong").status_code == 404
    assert client.get("/api/v1/public/approvals/garbage").status_code == 404

    changes = client.post(
        f"/api/v1/public/approvals/{token}",
        json={"decision": "changes", "name": "Dana"},
        headers=CLIENT_HEADER,
    )
    assert changes.json()["error"]["code"] == "COMMENT_REQUIRED"
    ok = client.post(
        f"/api/v1/public/approvals/{token}",
        json={"decision": "approve", "name": "Dana", "comment": "Looks great"},
        headers=CLIENT_HEADER,
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["data"]["decision"] == "approve" and not ok.json()["data"]["can_decide"]
    post = account.get(f"/api/v1/content/{post_id}").json()["data"]
    assert post["status"] == "APPROVED" and post["approved_by"] == "client:Dana"
    comments = account.get(f"/api/v1/content/{post_id}/comments").json()["data"]
    assert comments[-1]["source"] == "client" and comments[-1]["author_name"] == "Dana"
    again = client.post(
        f"/api/v1/public/approvals/{token}",
        json={"decision": "approve", "name": "Eve"},
        headers=CLIENT_HEADER,
    )
    assert again.json()["error"]["code"] == "ALREADY_DECIDED"
    assert account.get("/api/v1/notifications").json()["data"]["items"][0]["type"] == "client.approve"

    # Changes requested on a second post; revoked and expired links stop working.
    second = _post(account, "pricing")
    link = account.post(f"/api/v1/content/{second}/approval-links", json={}).json()["data"]
    t2 = link["path"].removeprefix("/approve/")
    asked = client.post(
        f"/api/v1/public/approvals/{t2}",
        json={"decision": "changes", "name": "Dana", "comment": "Use our new logo"},
        headers=CLIENT_HEADER,
    )
    assert asked.status_code == 200
    second_post = account.get(f"/api/v1/content/{second}").json()["data"]
    assert second_post["status"] == "DRAFT" and "Use our new logo" in second_post["rejection_reason"]
    link3 = account.post(f"/api/v1/content/{second}/approval-links", json={}).json()["data"]
    account.delete(f"/api/v1/content/{second}/approval-links/{link3['id']}")
    t3 = link3["path"].removeprefix("/approve/")
    assert "withdrawn" in client.get(f"/api/v1/public/approvals/{t3}").json()["error"]["message"]

    from app.repositories import get_store

    async def expire(link_id):
        with tenant(account.workspace_id):
            return await get_store().update_approval_link(link_id, expires_at=time.time() - 1)

    link4 = account.post(f"/api/v1/content/{second}/approval-links", json={}).json()["data"]
    assert account.client.portal.call(expire, link4["id"]) is not None
    t4 = link4["path"].removeprefix("/approve/")
    assert "expired" in client.get(f"/api/v1/public/approvals/{t4}").json()["error"]["message"]

    stranger = make_account("link-stranger@other.test", "Other Co")
    assert stranger.post(f"/api/v1/content/{post_id}/approval-links", json={}).status_code == 404


def test_monthly_usage_counts_posts_images_and_gpu_time(account, make_account):
    onboard(account)
    _pro(account)
    post_id = _post(account)
    assert (
        account.post("/api/v1/creative/posters", json={"post_id": post_id, "template": "quote"}).status_code
        == 200
    )

    async def gpu_job():
        with tenant(account.workspace_id):
            async with get_gpu_manager().use("image"):
                await asyncio.sleep(0.6)

    account.client.portal.call(gpu_job)
    data = account.get("/api/v1/workspaces/current/usage/monthly?months=3").json()["data"]
    assert len(data["months"]) == 3
    month = data["months"][-1]
    assert month["posts"] == 1 and month["images"] == 1 and month["ai_runs"] >= 1
    assert month["gpu_image_seconds"] == 1 and month["gpu_text_seconds"] == 0 and data["limits"]["ai_runs"]

    stranger = make_account("usage-stranger@other.test", "Other Co")
    assert stranger.get("/api/v1/workspaces/current/usage/monthly").json()["data"]["months"][-1]["posts"] == 0
