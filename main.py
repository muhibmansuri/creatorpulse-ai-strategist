"""FastAPI entry point for the Multi-Platform Social Media Analyzer & 1-Month Strategist."""

import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from services.gemini_service import generate_strategy_report
from services.instagram_service import fetch_instagram_profile
from services.youtube_service import fetch_youtube_profile

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="Social Media AI Strategist",
    description="Analyze YouTube & Instagram profiles and generate a 30-day growth & video plan.",
    version="1.0.0",
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class ScreenshotItem(BaseModel):
    mime_type: str = Field(default="image/png")
    data: str = Field(description="Base64-encoded image data without data URL prefix")


class AnalyzeRequest(BaseModel):
    profile_url: str = Field(default="", description="YouTube channel/video URL or Instagram profile URL")
    mode: Literal["audit", "competitor"] = Field(default="audit")
    niche: str = Field(default="", description="User's niche, business name, and primary goal")
    language: str = Field(default="English", description="Output report language")
    manual_notes: str = Field(default="", description="Optional manual bio/captions fallback")
    screenshots: list[ScreenshotItem] = Field(default_factory=list, description="Optional IG screenshots for Gemini Vision")
    gemini_api_key: str = Field(default="", description="Optional Gemini API key override")
    youtube_api_key: str = Field(default="", description="Optional YouTube API key override")
    apify_api_token: str = Field(default="", description="Optional Apify token override")


def _detect_platform(url: str, has_manual: bool) -> str:
    raw = url.strip()
    lower = raw.lower()
    if "youtube.com" in lower or "youtu.be" in lower:
        return "youtube"
    if raw.startswith("UC") and "/" not in raw and len(raw) >= 20:
        return "youtube"
    if "instagram.com" in lower:
        return "instagram"
    if lower or has_manual:
        # Default bare @handle or manual-only input to Instagram unless clearly YouTube
        return "instagram"
    raise ValueError("Please enter a YouTube or Instagram profile URL, or paste profile details.")


@app.get("/")
async def serve_index() -> FileResponse:
    """Serve the single-page web UI."""
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/health")
async def health_check() -> dict[str, object]:
    """Report server readiness and whether default env API keys are configured."""
    return {
        "status": "ok",
        "env_configured": {
            "gemini": bool(os.getenv("GEMINI_API_KEY", "").strip()),
            "youtube": bool(os.getenv("YOUTUBE_API_KEY", "").strip()),
            "apify": bool(os.getenv("APIFY_API_TOKEN", "").strip()),
        },
    }


@app.post("/api/analyze")
async def analyze_profile(payload: AnalyzeRequest) -> dict[str, object]:
    """Fetch profile data (YouTube/Instagram) and generate a 30-day AI strategy report."""
    gemini_key = payload.gemini_api_key.strip() or os.getenv("GEMINI_API_KEY", "").strip()
    youtube_key = payload.youtube_api_key.strip() or os.getenv("YOUTUBE_API_KEY", "").strip()
    apify_token = payload.apify_api_token.strip() or os.getenv("APIFY_API_TOKEN", "").strip()

    try:
        platform = _detect_platform(
            payload.profile_url,
            bool(payload.manual_notes.strip()) or bool(payload.screenshots),
        )

        if platform == "youtube":
            profile_data = await fetch_youtube_profile(payload.profile_url, youtube_key, max_videos=100)
        else:
            profile_data = await fetch_instagram_profile(
                payload.profile_url,
                apify_token=apify_token,
                manual_notes=payload.manual_notes,
                has_screenshots=bool(payload.screenshots),
            )

        report_markdown = await generate_strategy_report(
            profile_data=profile_data,
            mode=payload.mode,
            niche=payload.niche.strip(),
            language=payload.language.strip() or "English",
            api_key=gemini_key,
            screenshots=[s.model_dump() for s in payload.screenshots],
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Unexpected error ({type(exc).__name__}): {exc}") from exc

    return {
        "profile": profile_data,
        "report_markdown": report_markdown,
    }
