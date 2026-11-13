import pytest
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status

from apps.accounts.models import Organization, Membership
from apps.research.models import ResearchTopic, ResearchSource, ContentIdea
from apps.channels.models import VideoDraft
from apps.ai_engine.providers.factory import get_ai_provider
from apps.ai_engine.workflows.schemas import (
    ResearchReport,
    TopicAngles,
    ContentIdeaList,
    ScriptOutput,
    QualityReviewResult
)
from apps.ai_engine.workflows.graph import run_full_pipeline

User = get_user_model()

@pytest.mark.django_db
class TestAIResearchPipeline:
    def setup_method(self):
        self.client = APIClient()
        self.user_a = User.objects.create_user(username='researcher_a', password='password123')
        self.org_a = Organization.objects.create(name='AI Media Labs')
        Membership.objects.create(
            user=self.user_a,
            organization=self.org_a,
            role='OWNER',
            can_approve_videos=True
        )

        self.user_b = User.objects.create_user(username='researcher_b', password='password123')
        self.org_b = Organization.objects.create(name='Competitor Studios')
        Membership.objects.create(
            user=self.user_b,
            organization=self.org_b,
            role='OWNER',
            can_approve_videos=True
        )

        self.client.force_authenticate(user=self.user_a)

    def test_ai_provider_structured_generation(self):
        """Verify that provider validates structured output with Pydantic."""
        provider = get_ai_provider()
        health = provider.health_check()
        assert health['status'] in ['connected', 'offline', 'fallback_mode']

        # Test structured generation
        prompt = "Analyze YouTube topics around Python web automation."
        report = provider.generate_structured(
            prompt=prompt,
            schema=ResearchReport,
            system_prompt="Research analyst"
        )
        assert isinstance(report, ResearchReport)
        assert len(report.primary_topic) > 0
        assert len(report.core_insights) > 0

    def test_full_langgraph_pipeline_execution(self):
        """Execute full 5-agent LangGraph pipeline and verify state transitions."""
        result = run_full_pipeline(
            topic_title="LangGraph Multi-Agent Architecture",
            organization_id=str(self.org_a.id),
            language="en"
        )

        assert result['status'] in ['REVIEW_COMPLETED', 'REVISION_NEEDED']
        assert len(result['errors']) == 0
        assert len(result['step_history']) == 5
        assert "research_agent" in result['step_history']
        assert "topic_discovery_agent" in result['step_history']
        assert "strategy_agent" in result['step_history']
        assert "script_agent" in result['step_history']
        assert "review_agent" in result['step_history']
        assert result['tokens_consumed'] > 0

        # Verify artifacts persisted to PostgreSQL
        topic = ResearchTopic.objects.filter(organization=self.org_a, title="LangGraph Multi-Agent Architecture").first()
        assert topic is not None
        assert topic.sources.count() > 0
        assert topic.ideas.count() > 0

        # Verify video draft was automatically created in PENDING_APPROVAL status
        draft = VideoDraft.objects.filter(organization=self.org_a).first()
        assert draft is not None
        assert draft.status == 'PENDING_APPROVAL'
        assert draft.approved_by is None # Crucial: Not approved yet!

    def test_hindi_script_generation(self):
        """Verify that Hindi language scripts are generated with appropriate metadata."""
        result = run_full_pipeline(
            topic_title="Top 3 Free AI Tools for Students",
            organization_id=str(self.org_a.id),
            language="hi"
        )
        assert result['script'] is not None
        assert result['script']['language'] in ['hi', 'en']
        assert len(result['script']['scenes']) > 0
        assert len(result['script']['call_to_action']) > 0

    def test_trigger_pipeline_api(self):
        """Test triggering research via POST /api/v1/research/pipeline/trigger/."""
        url = reverse('trigger_research_pipeline')
        payload = {
            'topic': 'Next.js 15 Server Actions Deep Dive',
            'language': 'en',
            'async_execution': False
        }
        res = self.client.post(url, payload, format='json')
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert data['status'] == 'completed'
        assert data['ideas_count'] > 0
        assert data['script_generated'] is True

    def test_ai_provider_status_api(self):
        """Test GET /api/v1/research/status/ai/."""
        url = reverse('ai_provider_status')
        res = self.client.get(url)
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert 'provider' in data
        assert 'gpu' in data
        assert data['free_policy']['cost_per_token'] == 0.0

    def test_research_workspace_isolation(self):
        """Verify that Workspace B cannot view Workspace A research topics or ideas."""
        # 1. Create topic in Org A
        topic_a = ResearchTopic.objects.create(
            organization=self.org_a,
            title="Secret Strategy Org A",
            status="COMPLETED"
        )
        idea_a = ContentIdea.objects.create(
            organization=self.org_a,
            topic=topic_a,
            title="Idea A",
            format="SHORTS",
            audience_profile="Devs",
            content_angle="Speed",
            hook="Fast hook",
            rationale="Rationale"
        )

        # 2. Authenticate as User B from Org B
        self.client.force_authenticate(user=self.user_b)

        # 3. User B lists topics
        list_res = self.client.get(reverse('research_topic_list_create'))
        assert list_res.status_code == status.HTTP_200_OK
        results = list_res.json().get('results', list_res.json())
        topic_ids = [t['id'] for t in results]
        assert str(topic_a.id) not in topic_ids

        # 4. User B attempts direct detail GET
        detail_res = self.client.get(reverse('research_topic_detail', kwargs={'pk': topic_a.id}))
        assert detail_res.status_code == status.HTTP_404_NOT_FOUND

        # 5. User B lists ideas
        idea_res = self.client.get(reverse('content_idea_list'))
        assert idea_res.status_code == status.HTTP_200_OK
        idea_results = idea_res.json().get('results', idea_res.json())
        idea_ids = [i['id'] for i in idea_results]
        assert str(idea_a.id) not in idea_ids

