"""Google Gemini API integration for generating profile audits and 1-month plans."""

import json
from typing import Any

import httpx

GEMINI_MODELS = [
    "gemini-flash-latest",
    "gemini-3-flash-preview",
    "gemini-2.5-flash-lite",
]
GEMINI_URL_TEMPLATE = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "{model}:generateContent"
)


def _build_prompt(
    profile_data: dict[str, Any],
    mode: str,
    niche: str,
    language: str,
) -> str:
    """Construct a structured strategy prompt tailored to mode and output language."""
    mode_instruction = (
        "MODE: AUDIT MY PROFILE (Own Account Growth).\n"
        "Analyze the user's own account strengths, engagement bottlenecks, bio/positioning gaps, "
        "and build a practical 30-day growth & lead/view generation plan."
        if mode == "audit"
        else "MODE: MAKE VIDEOS LIKE THIS (Competitor / Inspiration Reverse-Engineering).\n"
        "The provided profile is a REFERENCE/INSPIRATION creator. Break down why their videos work "
        "(hooks, pacing, camera/lighting, editing, topics), and adapt their winning style into a "
        f"custom 30-day plan for the user's own niche/business: '{niche}'."
    )

    profile_json = json.dumps(profile_data, ensure_ascii=False, indent=2)

    return f"""You are an elite Social Media Growth Strategist, Short-Form Video Director, and Content Marketing Expert.

{mode_instruction}

TARGET NICHE / BUSINESS & GOAL: {niche or "Creator / Brand Growth"}
OUTPUT LANGUAGE: {language} (Write the ENTIRE response naturally in {language}. Keep technical terms like Hook, CTA, Reel, Shorts, Bio, AI Prompt clear and easy to follow.)

PROFILE DATA:
```json
{profile_json}
```

Generate a comprehensive, actionable strategy report using EXACTLY these four top-level Markdown `##` headings so the UI can parse them into tabs:

## 1. Profile Snapshot & Audit
- **Account Overview & Metrics Summary** (followers/subscribers, content volume, observed engagement patterns)
- **What Is Working Well** (backed by specific titles/posts/metrics from the data)
- **Key Bottlenecks & Growth Gaps** (why views/comments/conversions are limited)
- **Immediate Profile & Bio Fixes** (exact rewritten Bio/About text, Pinned Posts strategy, CTA / Comment-to-DM funnel)

## 2. Video Making Tips & Production Playbook
- **Hook Formula (First 2–3 Seconds):** 5 ready-to-use hook templates tailored to this niche
- **Visual, Camera & Lighting Guide:**
  - *Option A — AI / Flow Video Style:* Aesthetic rules, subtitle styling, sound design, pacing (cut every 2–3s)
  - *Option B — Self-Shoot Phone Guide:* Framing, eye-level angle, depth/background, lighting, mic/audio tips
- **Editing & Retention Checklist:** Caption structure, pattern interrupts, hashtag formula (8–12 focused tags)

## 3. 1-Month (30-Day) Content Plan & Scripts
Design a realistic **5-posts-per-week (20 posts + daily Stories)** 30-day plan split into two phases:
- **Phase 1 (Weeks 1–2): AI / Flow Cinematic Reels & Value Carousels**
- **Phase 2 (Weeks 3–4): Self-Shoot / Face-to-Camera & Proof Content**
- Present the 30-day calendar in clean weekly Markdown tables (`Day | Format | Topic & Hook | CTA`).

## 4. Video Production Pack (Scene-by-Scene)
For the **top 3 priority Reels/Videos** from the 30-day plan (e.g., Day 1, Day 5, and Day 15), provide a complete **Scene-by-Scene Production Breakdown** ready for Google Flow/Veo and CapCut/InVideo AI:
For each video, include:
- **Clean Spoken Voiceover Script** (in {language}, ready for TTS or recording, inside a code block)
- **Scene-by-Scene Table** (`Time | Scene & English Flow/Veo AI Prompt | Spoken Line | On-Screen Text & SFX`) with 4–5 scenes (2.5–5s each). Every Flow/Veo prompt MUST be in English, ultra-visual, 9:16 vertical, 4k, and ready to copy-paste into Google Flow/Veo.

Be specific, avoid generic fluff, and reference actual details from the profile data wherever available."""


async def generate_strategy_report(
    profile_data: dict[str, Any],
    mode: str,
    niche: str,
    language: str,
    api_key: str,
    screenshots: list[dict[str, str]] | None = None,
) -> str:
    """Call Gemini 2.5 Flash (with optional Vision screenshots) to generate the strategy report."""
    if not api_key:
        raise ValueError("GEMINI_API_KEY is required. Add it in .env or in the UI API Keys panel.")

    prompt = _build_prompt(profile_data, mode, niche, language)
    parts: list[dict[str, Any]] = [{"text": prompt}]
    for shot in (screenshots or [])[:3]:
        b64 = shot.get("data", "")
        mime = shot.get("mime_type", "image/png")
        if b64:
            parts.append({"inline_data": {"mime_type": mime, "data": b64}})

    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": {
            "temperature": 0.7,
            "maxOutputTokens": 8192,
        },
    }

    last_error = "Unknown Gemini API error"
    data: dict[str, Any] = {}

    async with httpx.AsyncClient(timeout=180.0) as client:
        for model in GEMINI_MODELS:
            try:
                resp = await client.post(
                    GEMINI_URL_TEMPLATE.format(model=model),
                    headers={
                        "Content-Type": "application/json",
                        "x-goog-api-key": api_key,
                    },
                    json=payload,
                )
            except httpx.HTTPError as exc:
                last_error = f"Gemini network/timeout error on {model} ({type(exc).__name__}): {exc}"
                continue
            if resp.status_code == 200:
                data = resp.json()
                break
            try:
                err_msg = resp.json().get("error", {}).get("message", resp.text)
            except Exception:
                err_msg = resp.text
            last_error = f"Gemini API error ({resp.status_code} on {model}): {err_msg}"
            # Retry next fallback model only on 404 (deprecated) or 503 (high demand)
            if resp.status_code not in (404, 503):
                raise ValueError(last_error)
        else:
            raise ValueError(last_error)
    candidates = data.get("candidates", [])
    if not candidates:
        raise ValueError("Gemini returned no candidates. Please try again.")

    parts = candidates[0].get("content", {}).get("parts", [])
    text = "".join(part.get("text", "") for part in parts).strip()
    if not text:
        raise ValueError("Gemini returned an empty response.")
    return text
