"""Instagram profile data fetcher via Apify with graceful Manual Paste fallback."""

from typing import Any
from urllib.parse import urlparse

import httpx

APIFY_SYNC_ENDPOINT = (
    "https://api.apify.com/v2/acts/apify~instagram-profile-scraper/"
    "run-sync-get-dataset-items"
)


def extract_instagram_username(url_or_handle: str) -> str:
    """Extract a clean Instagram username from a profile URL or @handle."""
    raw = url_or_handle.strip()
    if not raw:
        return ""
    if "instagram.com" not in raw.lower():
        return raw.lstrip("@").split("/")[0].strip()

    parsed = urlparse(raw if "://" in raw else f"https://{raw}")
    parts = [p for p in parsed.path.split("/") if p]
    if not parts:
        return ""
    if parts[0] in ("p", "reel", "reels", "stories", "explore"):
        return ""
    return parts[0].lstrip("@")


async def fetch_instagram_profile(
    url_or_handle: str,
    apify_token: str = "",
    manual_notes: str = "",
    has_screenshots: bool = False,
) -> dict[str, Any]:
    """Fetch Instagram profile via Apify if configured, else use manual notes or screenshots."""
    username = extract_instagram_username(url_or_handle)
    apify_error: str | None = None

    if apify_token and username:
        try:
            async with httpx.AsyncClient(timeout=50.0) as client:
                resp = await client.post(
                    APIFY_SYNC_ENDPOINT,
                    params={"token": apify_token, "timeout": 45},
                    json={"usernames": [username]},
                )
                if resp.status_code in (200, 201):
                    items = resp.json()
                    if isinstance(items, list) and items:
                        profile = items[0]
                        latest_posts = []
                        for post in (profile.get("latestPosts") or [])[:18]:
                            latest_posts.append(
                                {
                                    "type": post.get("type", "Post"),
                                    "url": post.get("url", ""),
                                    "caption": (post.get("caption") or "")[:300],
                                    "likes": post.get("likesCount", 0),
                                    "comments": post.get("commentsCount", 0),
                                    "views": post.get("videoViewCount", 0),
                                    "timestamp": str(post.get("timestamp", ""))[:10],
                                }
                            )
                        return {
                            "platform": "instagram",
                            "source": "apify",
                            "profile_name": profile.get("fullName") or username,
                            "handle": f"@{profile.get('username') or username}",
                            "bio": profile.get("biography", ""),
                            "external_url": profile.get("externalUrl", ""),
                            "followers": profile.get("followersCount", 0),
                            "following": profile.get("followsCount", 0),
                            "total_posts": profile.get("postsCount", len(latest_posts)),
                            "posts": latest_posts,
                        }
                    apify_error = "Apify returned empty data for this username."
                else:
                    apify_error = f"Apify HTTP {resp.status_code}"
        except Exception as exc:
            apify_error = str(exc)

    # Graceful fallback to manual paste or Gemini Vision screenshots
    if manual_notes.strip() or has_screenshots:
        return {
            "platform": "instagram",
            "source": "screenshot_vision" if has_screenshots else "manual_paste",
            "apify_note": apify_error,
            "profile_name": username or "Instagram Profile",
            "handle": f"@{username}" if username else "",
            "bio": manual_notes.strip() or "Analyze the attached Instagram profile/Reels screenshots.",
            "followers": None,
            "total_posts": None,
            "posts": [],
        }

    reason = (
        f"Apify fetch failed ({apify_error}). "
        if apify_error
        else "APIFY_API_TOKEN is not configured. "
    )
    raise ValueError(
        f"{reason}Please upload 1–2 Instagram profile screenshots or paste your Bio & recent captions in the fallback section."
    )
