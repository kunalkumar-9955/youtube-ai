import pytest
from django.urls import reverse
from rest_framework.test import APIClient
from apps.accounts.models import Organization, Membership
from apps.channels.models import YouTubeChannel, VideoDraft
from apps.seo_engine.services.title_generator import AITitleGenerator
from apps.seo_engine.services.description_generator import DescriptionGenerator
from apps.seo_engine.services.tags_generator import TagsHashtagsGenerator
from apps.seo_engine.services.seo_scorer import SEOQualityScorer
from apps.seo_engine.services.competitor_service import CompetitorResearchService
from apps.seo_engine.services.seo_orchestrator import SEOOrchestrator

@pytest.fixture
def seo_test_setup(db, django_user_model):
    user = django_user_model.objects.create_user(username='seouser', password='password123')
    org = Organization.objects.create(name='SEO Org', slug='seo-org')
    Membership.objects.create(user=user, organization=org, role='OWNER', can_approve_videos=True)
    channel = YouTubeChannel.objects.create(
        organization=org,
        channel_id='UC_seo_test_01',
        title='Tech Automation'
    )
    draft = VideoDraft.objects.create(
        organization=org,
        channel=channel,
        title='Docker CI/CD Pipeline',
        script='Step by step guide to automated Docker deployment.',
        description='Detailed tutorial on Docker automation.'
    )
    client = APIClient()
    client.force_authenticate(user=user)
    return {'user': user, 'org': org, 'channel': channel, 'draft': draft, 'client': client}

@pytest.mark.django_db
class TestSEOEngine:

    def test_title_generator_bilingual_and_formats(self):
        gen = AITitleGenerator()
        
        # English Long-form
        en_titles = gen.generate_titles("Kubernetes Deployment", language="en", video_format="LONG_FORM")
        assert len(en_titles) >= 3
        assert any("Kubernetes" in t['title'] for t in en_titles)
        assert all(t['char_count'] == len(t['title']) for t in en_titles)
        assert all('intent' in t for t in en_titles)

        # Hindi Long-form
        hi_titles = gen.generate_titles("Python", language="hi", video_format="LONG_FORM")
        assert len(hi_titles) >= 3
        assert any("Python" in t['title'] or "पायथन" in t['title'] for t in hi_titles)

        # Hinglish Shorts
        hinglish_shorts = gen.generate_titles("FastAPI", language="hinglish", video_format="SHORTS")
        assert len(hinglish_shorts) >= 2
        assert any("#shorts" in t['title'].lower() for t in hinglish_shorts)

    def test_description_generator_and_timestamp_honesty(self):
        gen = DescriptionGenerator()
        
        # Test without timestamps: must not fabricate timestamps
        desc_no_ts = gen.generate_description(
            topic="PostgreSQL 18 Indexing",
            script_summary="How B-tree and BRIN indexes work in Postgres.",
            target_keywords=["PostgreSQL", "B-tree", "Database Tuning"]
        )
        assert "TIMESTAMPS" not in desc_no_ts
        assert "PostgreSQL" in desc_no_ts
        assert "SUBSCRIBE" in desc_no_ts

        # Test with real timestamps
        timestamps = [
            {"time": "0:00", "title": "Introduction to Indexes"},
            {"time": "2:30", "title": "B-Tree Deep Dive"},
            {"time": "6:15", "title": "BRIN Index Optimization"}
        ]
        desc_with_ts = gen.generate_description(
            topic="PostgreSQL 18 Indexing",
            script_summary="How B-tree and BRIN indexes work in Postgres.",
            target_keywords=["PostgreSQL"],
            timestamps=timestamps
        )
        assert "TIMESTAMPS:" in desc_with_ts
        assert "0:00 - Introduction to Indexes" in desc_with_ts
        assert "6:15 - BRIN Index Optimization" in desc_with_ts

    def test_tags_generator_length_and_anti_spam(self):
        gen = TagsHashtagsGenerator()
        tags, hashtags = gen.generate_tags_and_hashtags(
            topic="React Server Components",
            script_text="Understanding hydration, server actions, and streaming in Next.js.",
            category="Web Development"
        )
        assert len(tags) >= 4
        assert "React Server Components" in tags
        # Guarantee tags total under 500 char YouTube limit
        assert sum(len(t) + 1 for t in tags) <= 500
        # Hashtags
        assert 1 <= len(hashtags) <= 5
        assert all(h.startswith('#') for h in hashtags)

    def test_seo_quality_scorer(self):
        scorer = SEOQualityScorer()
        
        # Strong metadata
        res_good = scorer.evaluate(
            title="Complete Kubernetes Deployment Guide for Developers in 2026",
            description="In this in-depth guide, we learn Kubernetes Deployment step by step with production best practices. Subscribe to the channel for more DevOps guides and drop a comment below!",
            tags=["Kubernetes Deployment", "Kubernetes", "DevOps", "Docker", "Cloud"],
            hashtags=["#Kubernetes", "#DevOps", "#CloudComputing"],
            focus_keyword="Kubernetes Deployment"
        )
        assert res_good['overall_score'] >= 75
        assert res_good['rating'] in ['GOOD', 'EXCELLENT']
        assert 'title_score' in res_good['breakdown']
        assert 'description_score' in res_good['breakdown']

        # Clickbait test
        res_clickbait = scorer.evaluate(
            title="GET 100% GUARANTEED VIRAL HACK IN SECONDS",
            description="Watch this now.",
            tags=[],
            hashtags=[],
            focus_keyword="FastAPI"
        )
        assert res_clickbait['overall_score'] < 50
        assert res_clickbait['rating'] == 'NEEDS_IMPROVEMENT'
        assert any("sensationalized" in s for s in res_clickbait['suggestions'])

    def test_competitor_research_service(self):
        service = CompetitorResearchService()
        assert service.parse_video_id("dQw4w9WgXcQ") == "dQw4w9WgXcQ"
        assert service.parse_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"
        assert service.parse_video_id("https://youtu.be/dQw4w9WgXcQ") == "dQw4w9WgXcQ"

        meta = service.fetch_public_metadata("dQw4w9WgXcQ")
        assert meta['video_id'] == "dQw4w9WgXcQ"
        assert 'data_origin' in meta
        assert 'insights' in meta
        assert 'title_length' in meta['insights']

    def test_seo_api_endpoints(self, seo_test_setup):
        client = seo_test_setup['client']
        
        # 1. Status API
        status_res = client.get('/api/v1/seo/status/')
        assert status_res.status_code == 200
        assert status_res.data['status'] == 'ready'

        # 2. Generate Package API
        gen_res = client.post('/api/v1/seo/analyses/', {
            'topic': 'Celery Worker Architecture',
            'script_summary': 'How task queuing works on Windows with Redis.',
            'language': 'en',
            'video_format': 'LONG_FORM'
        }, format='json')
        assert gen_res.status_code == 201
        assert gen_res.data['seo_score'] > 0
        assert len(gen_res.data['title_suggestions']) >= 3
        assert len(gen_res.data['tags']) >= 3

        # 3. Competitor Analyze API
        comp_res = client.post('/api/v1/seo/competitors/analyze/', {
            'url_or_id': 'dQw4w9WgXcQ'
        }, format='json')
        assert comp_res.status_code == 200
        assert comp_res.data['video_id'] == 'dQw4w9WgXcQ'

