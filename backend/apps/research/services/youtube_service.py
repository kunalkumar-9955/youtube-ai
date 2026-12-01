import os
import logging
from typing import Dict, List, Any, Optional
import httpx

logger = logging.getLogger('tubepilot.research.youtube')

class YouTubeResearchService:
    """
    Official and permitted YouTube data ingestion service.
    Complies strictly with YouTube Data API v3 terms:
    - Never scrapes private user or channel data.
    - Uses official API keys when configured in environment.
    - Never fabricates fake view counts or pretends heuristic data is real YouTube traffic.
    - Clearly distinguishes REAL_API results from HEURISTIC_ESTIMATION.
    """
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv('YOUTUBE_API_KEY', '')

    def get_status(self) -> Dict[str, Any]:
        """Returns the configuration and readiness status of the YouTube API service."""
        return {
            'api_configured': bool(self.api_key),
            'mode': 'LIVE_API' if self.api_key else 'OFFLINE_HEURISTIC',
            'real_data_available': bool(self.api_key),
            'quota_status': 'NORMAL' if self.api_key else 'NOT_APPLICABLE',
            'warning': None if self.api_key else 'YOUTUBE_API_KEY is not configured. Live search volumes, competitor subscriber counts, and real view metrics are UNAVAILABLE.',
        }

    def search_topic_videos(self, query: str, max_results: int = 5) -> Dict[str, Any]:
        """
        Retrieves video metadata for a search query.
        Returns a structured dictionary indicating whether results are from the real API
        or from local offline heuristic seeds.
        """
        if self.api_key:
            try:
                url = "https://www.googleapis.com/youtube/v3/search"
                params = {
                    'part': 'snippet',
                    'q': query,
                    'type': 'video',
                    'maxResults': min(max_results, 25),
                    'key': self.api_key,
                }
                with httpx.Client(timeout=10.0) as client:
                    res = client.get(url, params=params)
                    if res.status_code == 200:
                        items = res.json().get('items', [])
                        results = []
                        for item in items:
                            snippet = item.get('snippet', {})
                            video_id = item.get('id', {}).get('videoId')
                            results.append({
                                'title': snippet.get('title', ''),
                                'channel_title': snippet.get('channelTitle', ''),
                                'published_at': snippet.get('publishedAt', None),
                                'url': f"https://www.youtube.com/watch?v={video_id}" if video_id else '',
                                'source_type': 'YOUTUBE_API',
                                'view_count': 0, # Snippet endpoint does not provide views without an additional videos.list query
                                'relevance_score': 0.92,
                                'is_real_data': True,
                            })
                        return {
                            'data_origin': 'REAL_API',
                            'is_real_data': True,
                            'query': query,
                            'items': results,
                            'error': None,
                            'warning': None,
                        }
                    elif res.status_code == 403:
                        err_json = res.json().get('error', {})
                        err_msg = err_json.get('message', 'Quota exceeded or forbidden')
                        logger.warning("YouTube API 403 Forbidden: %s", err_msg)
                        return {
                            'data_origin': 'UNAVAILABLE',
                            'is_real_data': False,
                            'query': query,
                            'items': [],
                            'error': f"QUOTA_EXCEEDED_OR_FORBIDDEN: {err_msg}",
                            'warning': "YouTube Data API quota exceeded or access forbidden. Falling back to local offline heuristic seeds.",
                        }
                    else:
                        logger.warning("YouTube API HTTP %s: %s", res.status_code, res.text[:200])
                        return {
                            'data_origin': 'UNAVAILABLE',
                            'is_real_data': False,
                            'query': query,
                            'items': [],
                            'error': f"HTTP_{res.status_code}",
                            'warning': f"YouTube API returned HTTP {res.status_code}. Real data unavailable.",
                        }
            except Exception as e:
                logger.warning("YouTube Data API network failure: %s", e)
                return {
                    'data_origin': 'UNAVAILABLE',
                    'is_real_data': False,
                    'query': query,
                    'items': [],
                    'error': str(e),
                    'warning': "YouTube Data API connection failed. Real data unavailable.",
                }

        # Offline / No YouTube API Key Mode:
        # Query free public Wikipedia knowledge first rather than inventing synthetic channel titles.
        logger.info("YOUTUBE_API_KEY unconfigured; querying public knowledge sources for query: %s", query)
        from .knowledge_service import TopicKnowledgeService
        ks = TopicKnowledgeService()
        lang = 'hi' if ks.is_hindi_topic(query) else 'en'
        knowledge = ks.gather_topic_research(query, language=lang)
        wiki_sources = knowledge.get('sources', [])

        if wiki_sources:
            return {
                'data_origin': 'WIKIPEDIA_PUBLIC_KNOWLEDGE' if knowledge.get('is_verified_research') else 'OFFLINE_UNVERIFIED',
                'is_real_data': knowledge.get('is_verified_research', False),
                'query': query,
                'items': wiki_sources[:max_results],
                'knowledge': knowledge,
                'error': 'YOUTUBE_API_KEY_UNCONFIGURED',
                'warning': 'YouTube Data API metrics unavailable; grounded with public Wikipedia/knowledge references.' if knowledge.get('is_verified_research') else 'Live APIs unavailable; using explicitly unverified offline reference notes.',
            }

        # Pure offline minimal unverified placeholder without domain hallucination
        unverified_seed = [{
            'title': f"{query}",
            'channel_title': "Unverified Local Topic Query (Offline)",
            'published_at': None,
            'retrieval_date': knowledge.get('retrieval_date'),
            'supporting_claims': [],
            'url': f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}",
            'source_type': 'OFFLINE_UNVERIFIED',
            'view_count': 0,
            'relevance_score': 0.5,
            'is_real_data': False,
            'is_verified_source': False,
        }]
        return {
            'data_origin': 'OFFLINE_UNVERIFIED',
            'is_real_data': False,
            'query': query,
            'items': unverified_seed,
            'knowledge': knowledge,
            'error': 'API_KEY_UNCONFIGURED',
            'warning': 'YOUTUBE_API_KEY and live Wikipedia search unavailable. Topic claims are unverified.',
        }
