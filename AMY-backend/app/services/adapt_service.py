"""
Post versions for other networks (I38): Instagram, X and Facebook.

Rule based, no AI and no publishing: AMY only prepares text to copy and a poster
size to download. Limits are the networks' published limits; X counts every
link as 23 characters.
"""

import re
from typing import Any

URL_RE = re.compile(r"https?://\S+")
X_LIMIT = 280
X_URL_WEIGHT = 23
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")

PLATFORMS: dict[str, dict[str, Any]] = {
    "instagram": {"label": "Instagram", "limit": 2200, "hashtags": 5, "ratio": "4:5"},
    "x": {"label": "X", "limit": X_LIMIT, "hashtags": 2, "ratio": "16:9"},
    "facebook": {"label": "Facebook", "limit": 63206, "hashtags": 3, "ratio": "1:1"},
}


def _tag(value: Any) -> str:
    word = re.sub(r"[^\w]", "", str(value or "").lstrip("#"))
    return f"#{word}" if word else ""


def _hashtags(post: dict[str, Any], profile: dict[str, Any], limit: int) -> list[str]:
    seen: list[str] = []
    for raw in [*(post.get("hashtags") or []), *(profile.get("preferred_hashtags") or [])]:
        tag = _tag(raw)
        if tag and tag.lower() not in {t.lower() for t in seen}:
            seen.append(tag)
    return seen[:limit]


def _parts(post: dict[str, Any]) -> tuple[str, str, str]:
    clean = lambda v: str(v or "").strip()  # noqa: E731
    return clean(post.get("hook")), clean(post.get("body")), clean(post.get("cta"))


def x_length(text: str) -> int:
    """Characters as X counts them (links count as 23)."""

    return len(URL_RE.sub("x" * X_URL_WEIGHT, text))


def _join(*blocks: str) -> str:
    return "\n\n".join(b for b in blocks if b)


def _x_chunks(text: str, room: int) -> list[str]:
    """Pack sentences (then words) into pieces of at most ``room`` X characters."""

    pieces: list[str] = []
    for paragraph in [p.strip() for p in text.split("\n") if p.strip()]:
        for sentence in SENTENCE_RE.split(paragraph):
            words = sentence.split()
            while words:
                line = ""
                while words and x_length(f"{line} {words[0]}".strip()) <= room:
                    line = f"{line} {words.pop(0)}".strip()
                if not line:  # one word longer than a tweet
                    line = words.pop(0)[:room]
                if pieces and x_length(f"{pieces[-1]} {line}") <= room and not pieces[-1].endswith("\n"):
                    pieces[-1] = f"{pieces[-1]} {line}"
                else:
                    pieces.append(line)
    return pieces


def adapt_x(post: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    hook, body, cta = _parts(post)
    tags = " ".join(_hashtags(post, profile, PLATFORMS["x"]["hashtags"]))
    single = _join(hook, body, cta, tags)
    if x_length(single) <= X_LIMIT:
        return {"text": single, "parts": [single], "notes": []}

    room = X_LIMIT - len(" 99/99")
    tweets = _x_chunks(hook, room) + _x_chunks(body, room)
    tail = _join(cta, tags)
    if tail:
        tweets += _x_chunks(tail, room) if x_length(tail) > room else [tail]
    total = len(tweets)
    numbered = [f"{t} {i}/{total}" for i, t in enumerate(tweets, 1)]
    return {
        "text": "\n\n---\n\n".join(numbered),
        "parts": numbered,
        "notes": [f"Too long for one post on X, so it is split into a thread of {total}."],
    }


def adapt_instagram(post: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    hook, body, cta = _parts(post)
    notes = ["Instagram needs a picture: download the 4:5 poster below."]
    if URL_RE.search(_join(hook, body, cta)):
        notes.append("Links are not clickable in Instagram captions; they were replaced with 'link in bio'.")
    hook, body, cta = (URL_RE.sub("(link in bio)", p) for p in (hook, body, cta))
    tags = " ".join(_hashtags(post, profile, PLATFORMS["instagram"]["hashtags"]))
    limit = PLATFORMS["instagram"]["limit"]
    text = _join(hook, body, cta, tags)
    if len(text) > limit:
        room = limit - len(_join(hook, "", cta, tags)) - 6
        sentences, kept = SENTENCE_RE.split(body), ""
        for sentence in sentences:
            if len(f"{kept} {sentence}".strip()) > room:
                break
            kept = f"{kept} {sentence}".strip()
        text = _join(hook, kept + " …", cta, tags)
        notes.append("Shortened to Instagram's 2,200-character limit.")
    return {"text": text, "parts": [text], "notes": notes}


def adapt_facebook(post: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    hook, body, cta = _parts(post)
    tags = " ".join(_hashtags(post, profile, PLATFORMS["facebook"]["hashtags"]))
    text = _join(hook, body, cta, tags)
    return {"text": text, "parts": [text], "notes": []}


ADAPTERS = {"instagram": adapt_instagram, "x": adapt_x, "facebook": adapt_facebook}


def adapt(post: dict[str, Any], profile: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for platform, info in PLATFORMS.items():
        result = ADAPTERS[platform](post, profile)
        out.append(
            {
                "platform": platform,
                "label": info["label"],
                "limit": info["limit"],
                "length": max((x_length(p) if platform == "x" else len(p)) for p in result["parts"]),
                "ratio": info["ratio"],
                **result,
            }
        )
    return out
