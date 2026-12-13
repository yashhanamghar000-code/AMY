"""
Runs one task: picks the agent plan for the command's intent, runs the
agents in order and records progress. Called by the job runner with the
workspace context already bound.
"""

import asyncio
import logging
import re
import time
from typing import Any

from app import events
from app.orchestrator.agent_manager import AgentManager
from app.orchestrator.router import CommandRouter
from app.orchestrator.task_manager import ACTIVE_STATUSES
from app.repositories import get_store

logger = logging.getLogger(__name__)

PLANS: dict[str, list[str]] = {
    "RESEARCH": ["research"],
    "COMPETITOR_RESEARCH": ["competitor"],
    "KEYWORD_RESEARCH": ["keyword"],
    "CONTENT_GENERATION": ["content"],
    "CREATIVE_GENERATION": ["creative"],
    # research -> post -> poster, each step feeding the next
    "CAMPAIGN": ["research", "content", "creative"],
    # several posts (+ posters) for planned dates; run by _run_content_plan
    "CONTENT_PLAN": ["content", "creative"],
    # run by _run_intelligence (research / competitor modules)
    "TREND_SCAN": ["research"],
    "COMPETITOR_WATCH": ["competitor"],
    "LINKEDIN_PUBLISH": [],
    "LINKEDIN_SCHEDULE": [],
}

# Intents that call the AI provider (count towards the plan's AI runs).
AI_INTENTS = {
    "RESEARCH",
    "COMPETITOR_RESEARCH",
    "KEYWORD_RESEARCH",
    "CONTENT_GENERATION",
    "CREATIVE_GENERATION",
    "CAMPAIGN",
    "CONTENT_PLAN",
    "TREND_SCAN",
    "COMPETITOR_WATCH",
}

_WEEKS_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}


def plan_input_from_command(command: str) -> dict[str, Any]:
    """'Plan 4 weeks of posts' -> plan settings (Tue + Thu at 09:00 unless the task says otherwise)."""

    text = command.lower()
    match = re.search(r"\b(\d+|one|two|three|four|five|six|seven|eight)\s+weeks?\b", text)
    weeks = 1
    if match:
        word = match.group(1)
        weeks = int(word) if word.isdigit() else _WEEKS_WORDS[word]
    elif "month" in text:
        weeks = 4
    return {
        "weeks": max(1, min(8, weeks)),
        "weekdays": [1, 3],
        "time": "09:00",
        "with_posters": "poster" in text or "image" in text,
        "background": "brand",
    }

POSTER_KEYS = (
    "aspect_ratio", "layout", "style", "headline", "subtitle", "cta", "negative_prompt", "seed",
    "image_brief",
)

UNSUPPORTED_MESSAGES = {
    "LINKEDIN_SCHEDULE": (
        "Scheduling by chat command is not available. Open Posts, choose an "
        "approved post and use Schedule."
    ),
    "LINKEDIN_PUBLISH": (
        "Publishing needs an approved post. Open Posts, approve the draft and "
        "press Publish."
    ),
}


def intent_uses_ai(intent: str) -> bool:
    return intent in AI_INTENTS


_TOPIC_PREFIX = re.compile(
    r"^\s*(please\s+)?(can you\s+)?"
    r"(write|create|draft|generate|make|prepare|research|analy[sz]e|suggest|find|give me)\b"
    r"[^:]*?\b(about|on|for|regarding)\s+",
    re.IGNORECASE,
)


def topic_from_command(command: str) -> str:
    """'Write a LinkedIn post about our new rye bread' -> 'our new rye bread'."""

    topic = _TOPIC_PREFIX.sub("", command, count=1).strip(" .!?")
    return topic or command.strip()


class TaskExecutor:
    def __init__(self) -> None:
        self.router = CommandRouter()
        self.agent_manager = AgentManager()

    async def _input_for(
        self,
        intent: str,
        command: str,
        task: dict[str, Any],
        agent_name: str = "",
        results: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        store = get_store()
        if intent == "CAMPAIGN":
            return self._campaign_input(agent_name, command, task, results or {})
        if task.get("input"):
            return dict(task["input"])
        if intent == "CREATIVE_GENERATION":
            posts = await store.list_posts(limit=1)
            if not posts:
                raise ValueError(
                    "There is no post yet. Ask AMY to write a post first, then "
                    "create an image for it."
                )
            return {"post_id": posts[-1]["id"]}
        if intent == "COMPETITOR_RESEARCH":
            profile = await store.get_company_profile()
            competitors = profile.get("competitors") or [
                f"leading {profile.get('industry') or 'industry'} companies"
            ]
            return {"topic": topic_from_command(command), "competitors": competitors}
        return {"topic": topic_from_command(command)}

    @staticmethod
    def _campaign_input(
        agent_name: str, command: str, task: dict[str, Any], results: dict[str, Any]
    ) -> dict[str, Any]:
        given = dict(task.get("input") or {})
        topic = str(given.get("topic") or topic_from_command(command))
        if agent_name == "research":
            return {
                "topic": topic,
                "urls": given.get("urls") or [],
                "include_company_site": bool(given.get("include_company_site")),
            }
        if agent_name == "content":
            return {"topic": topic, "research_id": (results.get("research") or {}).get("research_id")}
        post_id = (results.get("content") or {}).get("post_id")
        if not post_id:
            raise ValueError("The post was not created, so there is nothing to illustrate.")
        return {"post_id": post_id, **{k: given[k] for k in POSTER_KEYS if given.get(k) not in (None, "")}}

    async def _run_agent(self, *, task_id: str, agent_name: str, input_data: dict[str, Any]):
        agent = self.agent_manager.create_agent(agent_name)
        self.agent_manager.register_active(task_id, agent)
        await events.publish({"type": "agent.started", "task_id": task_id, "agent": agent_name})
        await events.publish(
            {
                "type": "agent.progress",
                "task_id": task_id,
                "agent": agent_name,
                "progress": 15,
                "message": f"{agent.display_name} started working.",
            }
        )
        try:
            result = await agent.run(task_id=task_id, input_data=input_data)
            await events.publish(
                {
                    "type": "agent.progress",
                    "task_id": task_id,
                    "agent": agent_name,
                    "progress": 90,
                    "message": f"{agent.display_name} completed processing.",
                }
            )
            await events.publish(
                {"type": "agent.completed", "task_id": task_id, "agent": agent_name, "progress": 100}
            )
            return result
        finally:
            await self.agent_manager.remove_active(task_id)

    async def execute(self, task_id: str) -> None:
        store = get_store()
        task = await store.get_task(task_id)
        if task is None or task.get("status") not in ACTIVE_STATUSES:
            return  # cancelled before it started, or unknown

        command = task.get("command", "")
        intent = task.get("task_type") or self.router.classify(command)
        plan = [task["agent"]] if task.get("agent") else PLANS.get(intent, [])

        if intent in UNSUPPORTED_MESSAGES and not task.get("agent"):
            await store.update_task(
                task_id, status="FAILED", progress=100, error=UNSUPPORTED_MESSAGES[intent]
            )
            await events.publish(
                {
                    "type": "task.failed",
                    "task_id": task_id,
                    "intent": intent,
                    "error": UNSUPPORTED_MESSAGES[intent],
                }
            )
            return

        if not plan:
            await store.update_task(
                task_id,
                status="COMPLETED",
                progress=100,
                result={
                    "intent": intent,
                    "message": (
                        "AMY understood the command, but this capability is not "
                        "available yet. Try research, competitors, keywords, a "
                        "LinkedIn post or an image."
                    ),
                },
            )
            await events.publish({"type": "task.completed", "task_id": task_id, "intent": intent})
            return

        if await store.update_task_if(task_id, ACTIVE_STATUSES, status="RUNNING", progress=5) is None:
            return
        await events.publish({"type": "task.started", "task_id": task_id, "intent": intent})

        results: dict[str, Any] = {}
        try:
            if intent == "CONTENT_PLAN":
                await self._run_content_plan(task_id, task, command)
                return
            if intent in ("TREND_SCAN", "COMPETITOR_WATCH"):
                await self._run_intelligence(task_id, intent)
                return
            for index, agent_name in enumerate(plan):
                await store.update_task_if(
                    task_id, {"RUNNING"}, progress=min(90, 10 + index * 25)
                )
                input_data = await self._input_for(intent, command, task, agent_name, results)
                results[agent_name] = await self._run_agent(
                    task_id=task_id, agent_name=agent_name, input_data=input_data
                )

            done = await store.update_task_if(
                task_id,
                {"RUNNING"},
                status="COMPLETED",
                progress=100,
                result={"intent": intent, "agents": results},
            )
            if done is not None:
                await events.publish(
                    {"type": "task.completed", "task_id": task_id, "progress": 100, "result": results}
                )

        except asyncio.CancelledError:
            await store.update_task_if(task_id, ACTIVE_STATUSES, status="CANCELLED")
            await events.publish({"type": "task.cancelled", "task_id": task_id})
            raise

        except Exception as exc:
            logger.exception("Task %s failed.", task_id)
            message = _public_error(exc)
            await store.update_task_if(task_id, ACTIVE_STATUSES, status="FAILED", error=message)
            await events.publish({"type": "task.failed", "task_id": task_id, "error": message})


    async def _run_content_plan(self, task_id: str, task: dict[str, Any], command: str) -> None:
        """Calendar autopilot: drafts (+ posters) for planned dates, sent for approval.

        Nothing is scheduled or published: approvers review each post first.
        """

        from app.core.config import get_settings
        from app.core.tenancy import current_workspace_id
        from app.services import notification_service, planning_service, usage_service

        store = get_store()
        given = {**plan_input_from_command(command), **dict(task.get("input") or {})}
        slots = planning_service.plan_slots(
            int(given.get("weeks") or 1), list(given.get("weekdays") or [1, 3]),
            str(given.get("time") or "09:00"), given.get("timezone"),
        )
        # The command/endpoint paid for one AI run; the rest of the posts are charged here.
        extra = len(slots) - int(given.get("prepaid") or 1)
        if extra > 0:
            await usage_service.consume(current_workspace_id(), usage_service.AI_RUNS, extra)

        profile = await store.get_company_profile()
        pillars = planning_service.rotate_pillars(profile, await store.list_posts(), len(slots))
        topics = await planning_service.plan_topics(profile, pillars, get_settings().mock_mode)
        planned: list[dict[str, Any]] = []
        total = len(slots)
        for index, (when, pillar, topic) in enumerate(zip(slots, pillars, topics)):
            running = await store.update_task_if(
                task_id, {"RUNNING"}, progress=min(95, 5 + int(90 * index / total))
            )
            if running is None:
                return  # cancelled
            await events.publish({
                "type": "agent.progress", "task_id": task_id, "agent": "content",
                "progress": int(100 * index / total), "message": f"Writing post {index + 1} of {total}",
            })
            content = await self._run_agent(
                task_id=task_id, agent_name="content",
                input_data={
                    "topic": topic, "use_research": False,
                    **({"tone": given["tone"]} if given.get("tone") else {}),
                },
            )
            post_id = str((content or {}).get("post_id") or "")
            if not post_id:
                continue
            entry = {"post_id": post_id, "pillar": pillar, "topic": topic, "planned_at": when.isoformat()}
            if given.get("with_posters"):
                creative = await self._run_agent(
                    task_id=task_id, agent_name="creative",
                    input_data={"post_id": post_id, "background": given.get("background") or "brand"},
                )
                entry["asset_id"] = ((creative or {}).get("result") or {}).get("asset_id")
            await store.update_post(
                post_id, pillar=pillar, planned_at=entry["planned_at"], plan_task_id=task_id
            )
            await store.update_post_if(post_id, {"DRAFT"}, status="REVIEW")
            planned.append(entry)

        done = await store.update_task_if(
            task_id, {"RUNNING"}, status="COMPLETED", progress=100,
            result={"intent": "CONTENT_PLAN", "plan": planned, "agents": {}},
        )
        if done is None:
            return
        if planned:
            await notification_service.notify(
                "plan.ready", f"{len(planned)} planned posts are waiting for approval",
                body="AMY wrote them for the dates in the plan. Nothing is published until you approve "
                     "and schedule each post.",
                link="/calendar", audience="approvers", email=True,
            )
        await events.publish({"type": "task.completed", "task_id": task_id, "progress": 100})


    async def _run_intelligence(self, task_id: str, intent: str) -> None:
        """Trend radar or competitor watch (no extra agent: work done by the research modules)."""

        from app.services import intelligence_service, notification_service

        store = get_store()
        agent = "research" if intent == "TREND_SCAN" else "competitor"
        await events.publish({"type": "agent.started", "task_id": task_id, "agent": agent})
        profile = await store.get_company_profile()
        if intent == "TREND_SCAN":
            await events.publish({"type": "agent.progress", "task_id": task_id, "agent": agent,
                                  "progress": 20, "message": "Scanning today's news"})
            scan = await store.add_trend_scan(await intelligence_service.scan_trends(profile))
            result = {"intent": intent, "trend_scan_id": scan["id"], "items": len(scan["items"]),
                      "ideas": len(scan["ideas"]), "agents": {}}
            title = f"Trend radar: {len(scan['ideas'])} post ideas from today's news"
            note = ("trend.ready", title, "/research")
        else:
            watches = await store.list_watches()
            if not watches:
                raise ValueError("Add a competitor page to watch first (Research → Competitor watch).")
            results = []
            for index, watch in enumerate(watches):
                await events.publish({"type": "agent.progress", "task_id": task_id, "agent": agent,
                                      "progress": 10 + int(70 * index / len(watches)),
                                      "message": f"Checking {watch.get('name') or 'a competitor'}"})
                checked = await intelligence_service.check_watch(watch)
                await store.update_watch(
                    watch["id"], snapshot=checked.pop("snapshot"), last_checked_at=time.time(),
                    checks=int(watch.get("checks") or 0) + 1, last_error=checked["error"] or None,
                )
                results.append(checked)
            summary = await intelligence_service.summarize_report(profile, results)
            report = await store.add_competitor_report(
                {"summary": summary, "watches": results, "created_at": time.time()}
            )
            new_count = sum(len(r["new_items"]) for r in results)
            result = {"intent": intent, "report_id": report["id"], "new_items": new_count, "agents": {}}
            note = ("competitors.ready", f"Competitor watch: {new_count} new post(s)", "/research")
        await events.publish({"type": "agent.completed", "task_id": task_id, "agent": agent, "progress": 100})
        done = await store.update_task_if(
            task_id, {"RUNNING"}, status="COMPLETED", progress=100, result=result
        )
        if done is None:
            return
        await notification_service.notify(note[0], note[1], link=note[2])
        await events.publish({"type": "task.completed", "task_id": task_id, "progress": 100})


def _public_error(exc: Exception) -> str:
    """Errors shown to users: our own messages, never raw internals."""

    from app.core.exceptions import AMYException

    if isinstance(exc, ValueError):
        return str(exc)
    if isinstance(exc, AMYException):  # includes vendor-neutral AI errors
        return exc.message
    return "The task failed unexpectedly. Please try again."
