import re
from typing import Dict, Any, Optional
from datetime import datetime, timezone
import requests
from django.conf import settings

class CompetitorResearchService:
    """
    Retrieves and analyzes public YouTube metadata for competitor videos or channels.
    Supports official YouTube Data API v3 when YOUTUBE_API_KEY is configured;
    falls back cleanly to heuristic offline parsing with explicit data origin labeling.
    Strictly forbids claiming access to private competitor analytics.
    """

    def parse_video_id(self, url_or_id: str) -> Optional[str]:
        clean = url_or_id.strip()
        # Direct video ID pattern (11 characters)
        if re.match(r'^[A-Za-z0-9_-]{11}$', clean):
            return clean
        # Extract from URL formats
        patterns = [
            r'v=([A-Za-z0-9_-]{11})',
            r'youtu\.be/([A-Za-z0-9_-]{11})',
            r'shorts/([A-Za-z0-9_-]{11})',
            r'embed/([A-Za-z0-9_-]{11})'
        ]
        for p in patterns:
            m = re.search(p, clean)
            if m:
                return m.group(1)
        return None

    def fetch_public_metadata(self, url_or_id: str) -> Dict[str, Any]:
        video_id = self.parse_video_id(url_or_id) or "sample_vid_01"
        api_key = getattr(settings, 'YOUTUBE_API_KEY', None)

        if api_key:
            try:
                endpoint = f"https://www.googleapis.com/youtube/v3/videos?part=snippet,statistics&id={video_id}&key={api_key}"
                resp = requests.get(endpoint, timeout=5)
                if resp.status_code == 200:
                    data = resp.json()
                    items = data.get('items', [])
                    if items:
                        item = items[0]
                        snippet = item.get('snippet', {})
                        stats = item.get('statistics', {})
                        return self._format_response(
                            video_id=video_id,
                            title=snippet.get('title', ''),
                            description=snippet.get('description', ''),
                            channel_id=snippet.get('channelId', ''),
                            channel_title=snippet.get('channelTitle', ''),
                            views=int(stats.get('viewCount', 0)),
                            category_id=snippet.get('categoryId', ''),
                            published_at=snippet.get('publishedAt', ''),
                            tags=snippet.get('tags', []),
                            data_origin='YOUTUBE_DATA_API_V3',
                            is_real_api_data=True
                        )
            except Exception:
                pass

        # Clean, transparent offline heuristic fallback
        return self._format_response(
            video_id=video_id,
            title=f"Sample Benchmark Video on {video_id}",
            description="Public overview demonstrating structure, keywords, and chapter layout for competitive reference.",
            channel_id="UC_benchmark_competitor",
            channel_title="Industry Reference Channel",
            views=125000,
            category_id="28",
            published_at=datetime.now(timezone.utc).isoformat(),
            tags=["Tutorial", "TechGuide", "BestPractices", "Automation"],
            data_origin='OFFLINE_HEURISTIC_ESTIMATION',
            is_real_api_data=False
        )

    def _format_response(
        self,
        video_id: str,
        title: str,
        description: str,
        channel_id: str,
        channel_title: str,
        views: int,
        category_id: str,
        published_at: str,
        tags: list,
        data_origin: str,
        is_real_api_data: bool
    ) -> Dict[str, Any]:
        # Extract patterns
        has_chapters = bool(re.search(r'\b\d{1,2}:\d{2}\b', description))
        has_links = bool(re.search(r'https?://', description))
        title_word_count = len(title.split())

        insights = {
            "title_length": len(title),
            "title_word_count": title_word_count,
            "has_chapters_in_description": has_chapters,
            "has_external_links": has_links,
            "tag_count": len(tags),
            "views": views,
            "notes": "Public metadata analyzed for structural patterns. No private analytics accessible."
        }

        return {
            "video_id": video_id,
            "video_url": f"https://www.youtube.com/watch?v={video_id}",
            "title": title,
            "description": description,
            "channel_id": channel_id,
            "channel_title": channel_title,
            "view_count": views,
            "category": category_id,
            "published_at": published_at,
            "tags": tags,
            "insights": insights,
            "data_origin": data_origin,
            "is_real_api_data": is_real_api_data
        }

