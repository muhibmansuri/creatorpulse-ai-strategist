"""YouTube Data API v3 integration for fetching channel and recent video metrics."""

import re
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx

YOUTUBE_API_BASE = "https://www.googleapis.com/youtube/v3"


def _extract_youtube_target(url: str) -> tuple[str, str]:
    """Return (target_type, identifier) from a YouTube channel, ID, or video URL."""
    raw = url.strip()
    if raw.startswith("@"):
        return ("handle", raw)
    if raw.startswith("UC") and "/" not in raw and len(raw) >= 20:
        return ("channel_id", raw)

    parsed = urlparse(raw if "://" in raw else f"https://{raw}")
    host = parsed.netloc.lower()
    path = parsed.path.strip("/")

    if "youtu.be" in host and path:
        return ("video", path.split("/")[0])

    if path.startswith("watch"):
        vid = parse_qs(parsed.query).get("v", [""])[0]
        if vid:
            return ("video", vid)

    parts = [p for p in path.split("/") if p]
    if not parts:
        raise ValueError("Could not parse a YouTube channel or video from the provided URL.")

    if parts[0].startswith("@"):
        return ("handle", parts[0])
    if parts[0] == "channel" and len(parts) > 1:
        return ("channel_id", parts[1])
    if parts[0] in ("shorts", "live") and len(parts) > 1:
        return ("video", parts[1])
    if parts[0] in ("c", "user") and len(parts) > 1:
        return ("username", parts[1])

    # Fallback: treat first path segment as handle/custom name
    return ("handle", f"@{parts[0]}" if not parts[0].startswith("@") else parts[0])


def _parse_iso_duration_seconds(duration: str) -> int:
    """Convert ISO-8601 duration (e.g. PT1M15S) to total seconds."""
    match = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", duration or "")
    if not match:
        return 0
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    seconds = int(match.group(3) or 0)
    return hours * 3600 + minutes * 60 + seconds


async def fetch_youtube_profile(url: str, api_key: str, max_videos: int = 100) -> dict[str, Any]:
    """Fetch YouTube channel statistics and up to 100 latest videos/Shorts via YouTube Data API v3."""
    if not api_key:
        raise ValueError("YOUTUBE_API_KEY is required to fetch YouTube channels automatically.")

    target_type, identifier = _extract_youtube_target(url)

    async with httpx.AsyncClient(timeout=20.0) as client:
        channel_params: dict[str, str] = {
            "part": "snippet,statistics,contentDetails",
            "key": api_key,
        }

        if target_type == "video":
            vid_resp = await client.get(
                f"{YOUTUBE_API_BASE}/videos",
                params={"part": "snippet", "id": identifier, "key": api_key},
            )
            vid_resp.raise_for_status()
            items = vid_resp.json().get("items", [])
            if not items:
                raise ValueError("YouTube video not found or is private.")
            channel_params["id"] = items[0]["snippet"]["channelId"]
        elif target_type == "channel_id":
            channel_params["id"] = identifier
        elif target_type == "handle":
            channel_params["forHandle"] = identifier.lstrip("@")
        else:
            channel_params["forUsername"] = identifier

        ch_resp = await client.get(f"{YOUTUBE_API_BASE}/channels", params=channel_params)
        if ch_resp.status_code != 200:
            detail = ch_resp.json().get("error", {}).get("message", ch_resp.text)
            raise ValueError(f"YouTube API error: {detail}")

        ch_items = ch_resp.json().get("items", [])
        if not ch_items and target_type == "username":
            # Retry as handle in case /c/custom maps to @custom
            channel_params.pop("forUsername", None)
            channel_params["forHandle"] = identifier
            ch_resp = await client.get(f"{YOUTUBE_API_BASE}/channels", params=channel_params)
            ch_items = ch_resp.json().get("items", [])

        if not ch_items:
            raise ValueError("YouTube channel not found. Check the URL or handle.")

        channel = ch_items[0]
        snippet = channel.get("snippet", {})
        stats = channel.get("statistics", {})
        uploads_playlist = (
            channel.get("contentDetails", {})
            .get("relatedPlaylists", {})
            .get("uploads")
        )

        videos: list[dict[str, Any]] = []
        if uploads_playlist:
            video_ids: list[str] = []
            next_page_token: str | None = None

            while len(video_ids) < max_videos:
                batch_size = min(50, max_videos - len(video_ids))
                pl_params: dict[str, Any] = {
                    "part": "contentDetails",
                    "playlistId": uploads_playlist,
                    "maxResults": batch_size,
                    "key": api_key,
                }
                if next_page_token:
                    pl_params["pageToken"] = next_page_token

                pl_resp = await client.get(f"{YOUTUBE_API_BASE}/playlistItems", params=pl_params)
                if pl_resp.status_code != 200:
                    break
                pl_data = pl_resp.json()
                for item in pl_data.get("items", []):
                    vid_id = item.get("contentDetails", {}).get("videoId")
                    if vid_id:
                        video_ids.append(vid_id)
                next_page_token = pl_data.get("nextPageToken")
                if not next_page_token:
                    break

            for i in range(0, len(video_ids), 50):
                chunk = video_ids[i : i + 50]
                v_resp = await client.get(
                    f"{YOUTUBE_API_BASE}/videos",
                    params={
                        "part": "snippet,statistics,contentDetails",
                        "id": ",".join(chunk),
                        "key": api_key,
                    },
                )
                if v_resp.status_code != 200:
                    continue
                for v in v_resp.json().get("items", []):
                    v_snip = v.get("snippet", {})
                    v_stat = v.get("statistics", {})
                    v_dur = v.get("contentDetails", {}).get("duration", "")
                    dur_sec = _parse_iso_duration_seconds(v_dur)
                    desc = re.sub(r"\s+", " ", v_snip.get("description", "")).strip()
                    videos.append(
                        {
                            "id": v.get("id"),
                            "title": v_snip.get("title", ""),
                            "url": f"https://www.youtube.com/watch?v={v.get('id')}",
                            "published_at": v_snip.get("publishedAt", "")[:10],
                            "views": int(v_stat.get("viewCount", 0)),
                            "likes": int(v_stat.get("likeCount", 0)),
                            "comments": int(v_stat.get("commentCount", 0)),
                            "duration": v_dur,
                            "duration_seconds": dur_sec,
                            "format": "Short" if 0 < dur_sec <= 62 else "Long",
                            "description_snippet": desc[:160],
                        }
                    )

    shorts = [v for v in videos if v["format"] == "Short"]
    longs = [v for v in videos if v["format"] == "Long"]
    top_videos = sorted(videos, key=lambda x: x["views"], reverse=True)[:10]
    bottom_videos = sorted(videos, key=lambda x: x["views"])[:5]

    summary = {
        "analyzed_videos_count": len(videos),
        "shorts_count": len(shorts),
        "shorts_avg_views": round(sum(v["views"] for v in shorts) / len(shorts)) if shorts else 0,
        "long_count": len(longs),
        "long_avg_views": round(sum(v["views"] for v in longs) / len(longs)) if longs else 0,
        "top_10_videos": [
            {"title": v["title"], "views": v["views"], "likes": v["likes"], "format": v["format"], "published_at": v["published_at"]}
            for v in top_videos
        ],
        "lowest_5_videos": [
            {"title": v["title"], "views": v["views"], "format": v["format"], "published_at": v["published_at"]}
            for v in bottom_videos
        ],
    }

    return {
        "platform": "youtube",
        "source": "youtube_api_v3",
        "profile_name": snippet.get("title", ""),
        "handle": snippet.get("customUrl", ""),
        "bio": snippet.get("description", ""),
        "followers": int(stats.get("subscriberCount", 0)),
        "total_views": int(stats.get("viewCount", 0)),
        "total_posts": int(stats.get("videoCount", 0)),
        "analytics_summary": summary,
        "posts": videos[:30],
    }
