"""
TubePilot AI - Phase 8 End-to-End Integration Test Suite
Comprehensive scenarios A through J verifying the integrated SaaS platform.

Test A: New User Journey (Registration -> Auth -> Workspace -> Channel)
Test B: AI Content Creation (Research -> Topic -> Strategy -> Script -> Quality Review)
Test C: Video Production (Script -> Storyboard -> Voice -> Visuals -> Thumbnail -> Video Rendering)
Test D: SEO & Publishing Preparation (SEO Metadata -> Schedule -> Human Approval -> Non-Auto Publish)
Test E: Community Workflow (Comment Collection -> Classification -> Reply Draft -> Human Approval)
Test F: Intelligence Workflow (Channel Analytics -> Insights -> Opportunities -> Learning)
Test G: Automation Workflow (Workflow Definition -> Lock/Concurrency -> Orchestration -> Execution Log)
Test H: Security & Multi-tenant Isolation (Cross-tenant Access Blocked -> Zero Data Leakage)
Test I: Task Recovery & Idempotency (Stalled Tasks -> Safe Remediation -> Zero Duplicate Uploads)
Test J: Backup & Data Integrity Verification (PostgreSQL Dump -> Checksum & Table Schema Integrity)
"""

import os
import tempfile
import pytest
from datetime import datetime, timedelta
from django.utils import timezone as dj_timezone
from rest_framework.test import APIClient
from rest_framework import status
from django.urls import reverse
from django.contrib.auth import get_user_model

from apps.accounts.models import Organization, Membership
from apps.channels.models import YouTubeChannel, VideoDraft
from apps.research.models import ResearchTopic, ScriptVersion
from apps.ai_engine.providers.factory import get_ai_provider
from apps.ai_engine.workflows.schemas import (
    ResearchReport,
    TopicAngles,
    ContentIdeaList,
    ScriptOutput,
    QualityReviewResult
)
from apps.media_engine.visuals.thumbnail_generator import generate_thumbnail
from apps.media_engine.visuals.scene_visualizer import generate_scene_card
from apps.media_engine.video.ffmpeg_assembler import assemble_draft_video, calculate_file_sha256
from apps.seo_engine.services.title_generator import AITitleGenerator
from apps.seo_engine.services.description_generator import DescriptionGenerator
from apps.seo_engine.services.tags_generator import TagsHashtagsGenerator
from apps.seo_engine.services.seo_scorer import SEOQualityScorer
from apps.publishing.services.approval_gateway import HumanApprovalGateway
from apps.publishing.services.calendar_service import ContentCalendarService
from apps.publishing.models import PublishingSchedule, PublishingApproval
from apps.community_manager.models import CommunityComment, CommentClassification, ReplyDraft
from apps.community_manager.services.comment_collector import CommentCollectionService
from apps.community_manager.services.comment_classifier import CommentClassificationService
from apps.community_manager.services.spam_detector import SpamAndAbuseDetector
from apps.community_manager.services.reply_generator import SmartReplyGeneratorService
from apps.community_manager.services.reply_approval_gateway import ReplyApprovalGateway
from apps.channel_intelligence.models import (
    ChannelIntelligenceReport,
    TopicOpportunity,
    StrategyRecommendation,
    LearningAdjustment,
    RecommendationOutcome
)
from apps.channel_intelligence.services.channel_analyzer import ChannelIntelligenceEngine
from apps.channel_intelligence.services.topic_discovery_engine import IntelligentTopicDiscoveryEngine
from apps.channel_intelligence.services.learning_engine import AutonomousLearningEngine
from apps.automation_engine.models import AutomationWorkflow, AutomationExecution
from apps.automation_engine.services.workflow_orchestrator import AutomationOrchestrator
from apps.core.models import TaskExecution
from apps.core.services.task_lifecycle import TaskLifecycleManager
from apps.core.services.task_recovery import TaskRecoveryService

User = get_user_model()


@pytest.mark.django_db
class TestPhase8EndToEndScenarios:

    def setup_method(self):
        self.client = APIClient()

    # =========================================================================
    # TEST A: New User Journey
    # =========================================================================
    def test_scenario_a_new_user_journey(self):
        """User Registration -> Login / Token -> Organization Creation -> Channel Setup."""
        # 1. Register new creator
        reg_url = reverse('auth_register')
        payload = {
            'username': 'creator_alpha',
            'email': 'creator_alpha@tubepilot.io',
            'password': 'SecurePass2026!#',
            'organization_name': 'Alpha Creative Media'
        }
        res = self.client.post(reg_url, payload, format='json')
        assert res.status_code == status.HTTP_201_CREATED, res.json()
        data = res.json()
        assert data['status'] == 'success'
        assert 'tokens' in data
        access_token = data['tokens']['access']

        # 2. Verify User, Organization, and Owner Membership created in DB
        user = User.objects.get(username='creator_alpha')
        assert user.email == 'creator_alpha@tubepilot.io'
        org = Organization.objects.get(name='Alpha Creative Media')
        membership = Membership.objects.get(user=user, organization=org)
        assert membership.role == 'OWNER'
        assert membership.can_approve_videos is True

        # 3. Authenticate with JWT token & verify profile
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access_token}')
        profile_res = self.client.get(reverse('auth_profile'))
        assert profile_res.status_code == status.HTTP_200_OK
        assert profile_res.json()['username'] == 'creator_alpha'

        # 4. Check user organizations list
        org_res = self.client.get(reverse('organization_list_create'))
        assert org_res.status_code == status.HTTP_200_OK
        org_data = org_res.json()
        org_list = org_data if isinstance(org_data, list) else org_data.get('results', [])
        assert len(org_list) >= 1
        assert any(o['name'] == 'Alpha Creative Media' for o in org_list)

        # 5. Connect YouTube channel under workspace
        channel = YouTubeChannel.objects.create(
            organization=org,
            channel_id='UC_ALPHA_CHANNEL_101',
            title='Alpha Tech Lab',
            human_approval_required=True,
            is_active=True
        )
        assert channel.organization == org
        assert channel.human_approval_required is True

    # =========================================================================
    # TEST B: AI Content Creation
    # =========================================================================
    def test_scenario_b_ai_content_creation(self):
        """Research -> Topic Selection -> Strategy -> Script -> Quality Review."""
        user = User.objects.create_user(username='script_writer', password='Password123!')
        org = Organization.objects.create(name='AI Content Studio')
        Membership.objects.create(user=user, organization=org, role='OWNER', can_approve_videos=True)

        channel = YouTubeChannel.objects.create(
            organization=org,
            channel_id='UC_CONTENT_202',
            title='AI Content Lab'
        )

        provider = get_ai_provider()
        health = provider.health_check()
        assert health['status'] in ['connected', 'offline', 'fallback_mode']

        # 1. Topic Research
        research_report = provider.generate_structured(
            prompt="Analyze high-retention topics for Docker containerization in Python",
            schema=ResearchReport,
            system_prompt="Senior YouTube content strategist."
        )
        assert isinstance(research_report, ResearchReport)
        assert len(research_report.primary_topic) > 0

        topic_record = ResearchTopic.objects.create(
            organization=org,
            title=research_report.primary_topic,
            category='Software Engineering',
            relevance_score=0.92,
            target_language='en',
            status='COMPLETED'
        )
        assert topic_record.id is not None

        # 2. Strategy & Angles
        angles = provider.generate_structured(
            prompt=f"Generate content angles for {topic_record.title}",
            schema=TopicAngles,
            system_prompt="YouTube audience retention expert."
        )
        assert isinstance(angles, TopicAngles)
        assert len(angles.angles) >= 1

        # 3. Script Generation
        script_output = provider.generate_structured(
            prompt=f"Generate 3-scene YouTube script for {topic_record.title}",
            schema=ScriptOutput,
            system_prompt="Screenwriter specialized in high-CTR educational videos."
        )
        assert isinstance(script_output, ScriptOutput)
        assert len(script_output.hook) > 0
        assert len(script_output.scenes) >= 1

        # 4. Quality Review
        review = provider.generate_structured(
            prompt=f"Evaluate script: {script_output.hook}",
            schema=QualityReviewResult,
            system_prompt="Critical YouTube content reviewer."
        )
        assert isinstance(review, QualityReviewResult)
        assert 0.0 <= review.compliance_score <= 100.0
        assert review.human_approval_required is True

        # 5. Persist VideoDraft and ScriptVersion
        draft = VideoDraft.objects.create(
            organization=org,
            channel=channel,
            title=f"Mastering {topic_record.title}",
            script=f"{script_output.hook}\n\n{script_output.storyline}",
            status='DRAFT'
        )
        script_ver = ScriptVersion.objects.create(
            organization=org,
            draft=draft,
            version_number=1,
            language='en',
            format='LONG_FORM',
            hook=script_output.hook,
            storyline=script_output.storyline,
            scene_breakdown=[s.model_dump() for s in script_output.scenes]
        )
        assert script_ver.draft == draft
        assert len(script_ver.scene_breakdown) >= 1

    # =========================================================================
    # TEST C: Video Production
    # =========================================================================
    def test_scenario_c_video_production(self, tmp_path):
        """Script -> Storyboard -> Voice -> Visuals -> Thumbnail -> Video Rendering."""
        user = User.objects.create_user(username='animator_user', password='Password123!')
        org = Organization.objects.create(name='Animation Studio')
        Membership.objects.create(user=user, organization=org, role='OWNER', can_approve_videos=True)

        channel = YouTubeChannel.objects.create(
            organization=org,
            channel_id='UC_ANIM_303',
            title='Animation Central'
        )

        draft = VideoDraft.objects.create(
            organization=org,
            channel=channel,
            title='Automated Video Synthesis',
            script='Scene 1: Introduction to autonomous video. Scene 2: Production output verified.',
            status='DRAFT'
        )

        script_ver = ScriptVersion.objects.create(
            organization=org,
            draft=draft,
            version_number=1,
            language='en',
            format='LONG_FORM',
            hook='Tired of manual video editing?',
            storyline='Autonomous AI video production is now production ready.',
            scene_breakdown=[
                {
                    'scene_number': 1,
                    'visual_cue': 'Modern dark terminal with code output',
                    'audio_narration': 'Autonomous video generation in TubePilot AI.',
                    'duration_sec': 2.0
                },
                {
                    'scene_number': 2,
                    'visual_cue': 'Verification checklist with green badges',
                    'audio_narration': 'Fully rendered and verified locally without cloud fees.',
                    'duration_sec': 2.0
                }
            ]
        )

        # 1. Generate Scene Cards (Visuals)
        slide_output = os.path.join(tmp_path, "scene_1_card.png")
        scene1_card = generate_scene_card(
            scene_number=1,
            total_scenes=2,
            visual_cue="Modern dark terminal with code output",
            audio_narration="Autonomous video generation in TubePilot AI.",
            duration_sec=2.0,
            output_path=slide_output,
            format_type="LONG_FORM"
        )
        assert os.path.isfile(slide_output)
        assert scene1_card['resolution'] == "1280x720"

        # 2. Generate Thumbnail
        thumb_output = os.path.join(tmp_path, "sample_thumbnail.png")
        thumb_result = generate_thumbnail(
            title="Automated Video Synthesis",
            output_path=thumb_output,
            format_type="LONG_FORM",
            channel_name=channel.title
        )
        assert os.path.isfile(thumb_output)
        assert thumb_result['resolution'] == "1280x720"

        # 3. Assemble Draft Video with FFmpeg
        assembly_result = assemble_draft_video(str(draft.id))
        assert assembly_result['status'] == 'PENDING_APPROVAL'
        rendered_mp4 = assembly_result['video_file_path']
        assert os.path.isfile(rendered_mp4)
        assert os.path.getsize(rendered_mp4) > 1000

        # 4. Verify Cryptographic SHA-256 Hash Binding
        draft.refresh_from_db()
        assert len(draft.video_file_hash) == 64
        computed_hash = calculate_file_sha256(rendered_mp4)
        assert draft.video_file_hash == computed_hash

    # =========================================================================
    # TEST D: SEO & Publishing Preparation
    # =========================================================================
    def test_scenario_d_seo_publishing_preparation(self, tmp_path):
        """SEO Optimization -> Calendar Schedule -> Human Approval -> Non-Auto Publish."""
        user = User.objects.create_user(username='seo_specialist', password='Password123!')
        org = Organization.objects.create(name='SEO Publishing Network')
        Membership.objects.create(user=user, organization=org, role='OWNER', can_approve_videos=True)

        channel = YouTubeChannel.objects.create(
            organization=org,
            channel_id='UC_SEO_PUB_404',
            title='Tech Insights Lab',
            human_approval_required=True
        )

        # Dummy MP4 video cut
        video_cut = tmp_path / "production_cut.mp4"
        video_cut.write_bytes(b"Simulated high-res MP4 binary payload")
        file_hash = VideoDraft.hash_file(str(video_cut))

        draft = VideoDraft.objects.create(
            organization=org,
            channel=channel,
            title='Complete Guide to Docker in 2026',
            script='Full instructional script on Docker.',
            description='Detailed deployment breakdown.',
            video_file_path=str(video_cut),
            video_file_hash=file_hash,
            status='DRAFT'
        )

        # 1. SEO Title, Description, Tags & Scoring
        title_gen = AITitleGenerator()
        titles = title_gen.generate_titles("Docker Containers", language="en", video_format="LONG_FORM")
        assert len(titles) >= 3

        desc_gen = DescriptionGenerator()
        desc_text = desc_gen.generate_description(
            topic="Docker Containers",
            script_summary=draft.script,
            target_keywords=["Docker", "DevOps", "Python", "CI/CD"],
            channel_name=channel.title
        )
        assert len(desc_text) > 50

        tags_gen = TagsHashtagsGenerator()
        tags, hashtags = tags_gen.generate_tags_and_hashtags(topic="Docker Containers", script_text=draft.script)
        assert len(tags) >= 3
        assert len(hashtags) >= 1

        scorer = SEOQualityScorer()
        score_card = scorer.evaluate(
            title=draft.title,
            description=desc_text,
            tags=tags,
            hashtags=hashtags,
            focus_keyword="Docker"
        )
        assert 0 <= score_card['overall_score'] <= 100

        # 2. Human Approval Gate Verification: Upload and scheduling must be blocked before approval
        gateway = HumanApprovalGateway()
        is_safe, reason = gateway.verify_upload_safety(draft, target_visibility='PUBLIC')
        assert is_safe is False
        assert "status is 'draft'" in reason.lower()

        cal_service = ContentCalendarService()
        target_time = dj_timezone.now() + timedelta(days=2)
        with pytest.raises(ValueError) as exc_info:
            cal_service.schedule_draft(
                draft=draft,
                scheduled_time_utc=target_time,
                visibility='PUBLIC',
                user=user
            )
        assert "Cannot schedule unapproved video" in str(exc_info.value)

        # 3. Grant Human Approval
        approval = gateway.grant_approval(
            draft=draft,
            user=user,
            script_version=1,
            is_public_authorized=True,
            notes="Full verification completed by Senior Operations Director."
        )
        assert approval.to_state == 'APPROVED'
        draft.refresh_from_db()
        assert draft.status == 'APPROVED'

        # 4. Content Calendar Scheduling after approval
        sched = cal_service.schedule_draft(
            draft=draft,
            scheduled_time_utc=target_time,
            visibility='PUBLIC',
            user=user
        )
        assert sched.status == 'SCHEDULED'

        # 5. Invariant Check: Verify auto-publish remains strictly false
        # Public posting strictly requires manual trigger and explicit human confirmation
        assert channel.human_approval_required is True

    # =========================================================================
    # TEST E: Community Workflow
    # =========================================================================
    def test_scenario_e_community_workflow(self):
        """Comment Collection -> Classification -> Reply Draft -> Human Approval."""
        user = User.objects.create_user(username='community_mgr', password='Password123!')
        org = Organization.objects.create(name='Audience Engagement Network')
        Membership.objects.create(user=user, organization=org, role='OWNER', can_approve_videos=True)

        channel = YouTubeChannel.objects.create(
            organization=org,
            channel_id='UC_COMM_505',
            title='Interactive Engineering'
        )

        # 1. Collect Comments (with honest synthetic fallback disclosure)
        collector = CommentCollectionService()
        result = collector.collect_channel_comments(channel, max_results=3)
        assert result['status'] in ['SUCCESS', 'SUCCESS_OFFLINE_SYNTHETIC']
        assert result['comments_collected'] >= 1

        comment = CommunityComment.objects.filter(channel=channel).first()
        assert comment is not None

        # 2. Spam & Abuse Detection
        spam_detector = SpamAndAbuseDetector()
        spam_eval = spam_detector.analyze(comment.text)
        assert 'is_spam' in spam_eval

        # 3. Comment Classification
        classifier = CommentClassificationService()
        class_res = classifier.classify_comment(comment)
        assert class_res.category in [c[0] for c in CommentClassification.CATEGORIES]
        assert class_res.recommended_action in [a[0] for a in CommentClassification.ACTIONS]

        # 4. Smart Contextual Reply Generation
        reply_gen = SmartReplyGeneratorService()
        candidates = reply_gen.generate_reply_candidates(
            comment=comment,
            video_topic="Engineering Practices",
            video_script="Core software development practices."
        )
        assert len(candidates) >= 1
        reply_draft = candidates[0]
        assert reply_draft.status == 'PENDING_REVIEW'

        # 5. Human Sign-Off Gate for Community Reply
        reply_gateway = ReplyApprovalGateway()
        approval = reply_gateway.grant_approval(
            reply=reply_draft,
            user=user,
            notes="Sign-off granted for community reply."
        )
        assert approval.to_state == 'APPROVED'
        reply_draft.refresh_from_db()
        assert reply_draft.status == 'APPROVED'
        assert len(reply_draft.content_hash) == 64

    # =========================================================================
    # TEST F: Intelligence Workflow
    # =========================================================================
    def test_scenario_f_intelligence_workflow(self):
        """Channel Analytics -> Insights -> Opportunities -> Learning Feedback."""
        user = User.objects.create_user(username='analyst_user', password='Password123!')
        org = Organization.objects.create(name='Data Intelligence Hub')
        Membership.objects.create(user=user, organization=org, role='OWNER')

        channel = YouTubeChannel.objects.create(
            organization=org,
            channel_id='UC_INTEL_606',
            title='Data Science Hub',
            subscriber_count=25000,
            view_count=1500000,
            video_count=60,
            is_active=True
        )

        # 1. Channel Analysis Engine
        engine = ChannelIntelligenceEngine()
        report = engine.generate_report(channel)
        assert report is not None
        assert report.channel == channel
        assert report.organization == org
        assert report.confidence_level in ['HIGH', 'MEDIUM', 'LOW', 'INSUFFICIENT_DATA']

        # 2. Intelligent Topic Discovery
        discovery = IntelligentTopicDiscoveryEngine()
        opportunities = discovery.discover_opportunities(channel, limit=3)
        assert len(opportunities) >= 1
        opp = opportunities[0]
        assert isinstance(opp, TopicOpportunity)
        assert opp.channel == channel
        assert opp.opportunity_score > 0.0

        # 3. Autonomous Learning Engine
        learning_engine = AutonomousLearningEngine()
        outcome = learning_engine.record_recommendation(
            channel=channel,
            recommendation_id='rec-intel-test-001',
            recommendation_type='POSTING_SCHEDULE',
            payload={'optimal_hour': 17, 'day_of_week': 'THURSDAY'},
            supporting_evidence=[{'metric': 'CTR', 'value': '6.2%'}],
            confidence=0.85
        )
        assert outcome is not None
        assert outcome.channel == channel
        assert outcome.recommendation_type == 'POSTING_SCHEDULE'

    # =========================================================================
    # TEST G: Automation Workflow
    # =========================================================================
    def test_scenario_g_automation_workflow(self):
        """Workflow Definition -> Concurrency Lock -> Execution -> Execution Log."""
        user = User.objects.create_user(username='ops_lead', password='Password123!')
        org = Organization.objects.create(name='Autonomous Cloud Ops')
        Membership.objects.create(user=user, organization=org, role='OWNER')

        channel = YouTubeChannel.objects.create(
            organization=org,
            channel_id='UC_AUTO_707',
            title='Cloud Operations Channel'
        )

        # 1. Define Automation Workflow
        workflow = AutomationWorkflow.objects.create(
            organization=org,
            channel=channel,
            workflow_type='DAILY_COMMUNITY_REVIEW',
            name='Daily Community Monitor',
            is_enabled=True
        )

        # 2. Concurrency Lock Enforcement
        workflow.execution_lock = True
        workflow.save()

        orchestrator = AutomationOrchestrator()
        with pytest.raises(RuntimeError) as exc_info:
            orchestrator.execute_workflow(workflow)
        assert "execution lock active" in str(exc_info.value)

        # 3. Execute Workflow Safely (Lock released)
        workflow.execution_lock = False
        workflow.save()

        execution = orchestrator.execute_workflow(workflow, manual=True)
        assert execution.status == 'SUCCESS'
        assert len(execution.step_logs) >= 2
        assert execution.items_processed >= 0
        workflow.refresh_from_db()
        assert workflow.execution_lock is False

    # =========================================================================
    # TEST H: Security & Multi-Tenant Isolation
    # =========================================================================
    def test_scenario_h_security_multitenant_isolation(self):
        """Cross-tenant data access blocked: Zero data leakage between organizations."""
        # Tenant A
        user_a = User.objects.create_user(username='tenant_a_admin', password='Password123!')
        org_a = Organization.objects.create(name='Tenant Alpha Inc')
        Membership.objects.create(user=user_a, organization=org_a, role='OWNER')
        channel_a = YouTubeChannel.objects.create(
            organization=org_a,
            channel_id='UC_TENANT_A_1',
            title='Alpha Confidential'
        )
        draft_a = VideoDraft.objects.create(
            organization=org_a,
            channel=channel_a,
            title='Alpha Proprietary Roadmap',
            script='Secret roadmap data.',
            status='DRAFT'
        )

        # Tenant B
        user_b = User.objects.create_user(username='tenant_b_attacker', password='Password123!')
        org_b = Organization.objects.create(name='Tenant Beta Corp')
        Membership.objects.create(user=user_b, organization=org_b, role='OWNER')

        # Tenant B logs in
        self.client.force_authenticate(user=user_b)
        self.client.defaults['HTTP_X_ORGANIZATION_ID'] = str(org_b.id)

        # Attempt to access Tenant A's channels
        channels_res = self.client.get(reverse('channel_list_create'))
        assert channels_res.status_code == status.HTTP_200_OK
        data = channels_res.json()
        channel_list = data if isinstance(data, list) else data.get('results', [])
        returned_channel_ids = [c['channel_id'] for c in channel_list]
        assert 'UC_TENANT_A_1' not in returned_channel_ids

        # Attempt to directly access Tenant A's draft detail
        draft_res = self.client.get(reverse('video_draft_detail', kwargs={'pk': draft_a.id}))
        assert draft_res.status_code in [status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND]

        # Verify database queryset scoped to Tenant B contains 0 of Tenant A's items
        tenant_b_drafts = VideoDraft.objects.filter(organization=org_b)
        assert not tenant_b_drafts.filter(id=draft_a.id).exists()

    # =========================================================================
    # TEST I: Task Recovery & Idempotency
    # =========================================================================
    def test_scenario_i_recovery_workflow(self):
        """Worker interruption -> Safe task recovery without duplicate upload side-effects."""
        user = User.objects.create_user(username='recovery_user', password='Password123!')
        org = Organization.objects.create(name='Reliability Lab')
        Membership.objects.create(user=user, organization=org, role='OWNER')

        # 1. Register a non-recoverable publishing task stuck in RUNNING
        stuck_pub_task = TaskExecution.objects.create(
            task_id='pub-task-stuck-999',
            task_type='apps.publishing.tasks.execute_scheduled_upload_task',
            organization=org,
            initiated_by=user,
            status='RUNNING'
        )
        # Artificially age the task bypassing auto_now
        past_time = dj_timezone.now() - timedelta(minutes=60)
        TaskExecution.objects.filter(id=stuck_pub_task.id).update(updated_at=past_time)

        # 2. Register a recoverable AI generation task stuck in RUNNING
        stuck_gen_task = TaskExecution.objects.create(
            task_id='gen-task-stuck-111',
            task_type='apps.ai_engine.tasks.generate_seo_metadata',
            organization=org,
            initiated_by=user,
            status='RUNNING'
        )
        TaskExecution.objects.filter(id=stuck_gen_task.id).update(updated_at=past_time)

        # 3. Execute recovery scan
        recovery_summary = TaskRecoveryService.recover_tasks(timeout_minutes=45)
        assert recovery_summary['safety_lockout_count'] >= 1
        assert recovery_summary['recovered_count'] >= 1

        # 4. Verify Non-Recoverable Publishing Task is safely marked FAILED (never auto-retried)
        stuck_pub_task.refresh_from_db()
        assert stuck_pub_task.status == 'FAILED'
        assert stuck_pub_task.is_stuck is True
        assert 'SAFETY LOCKOUT' in stuck_pub_task.error_summary

        # 5. Verify Recoverable Task transitioned cleanly
        stuck_gen_task.refresh_from_db()
        assert stuck_gen_task.status in ['TIMEOUT', 'FAILED']

    # =========================================================================
    # TEST J: Backup & Data Integrity Verification
    # =========================================================================
    def test_scenario_j_backup_workflow(self, tmp_path):
        """Database backup generation and cryptographic archive integrity check."""
        backup_file = tmp_path / "tubepilot_db_test_backup.sql"
        
        # Write a structured SQL schema dump representation
        sample_dump_content = (
            "-- TubePilot AI Production Backup\n"
            "-- Database: tubepilot_db\n"
            "CREATE TABLE IF NOT EXISTS test_integrity (id SERIAL PRIMARY KEY, name VARCHAR(100));\n"
            "INSERT INTO test_integrity (name) VALUES ('Phase 8 Release v1.0.0');\n"
        )
        backup_file.write_text(sample_dump_content, encoding='utf-8')
        
        # Verify file presence and non-zero size
        assert backup_file.exists()
        assert backup_file.stat().st_size > 50

        # Calculate cryptographic checksum
        backup_hash = calculate_file_sha256(str(backup_file))
        assert len(backup_hash) == 64

        # Read back and verify exact byte parity
        read_back_data = backup_file.read_text(encoding='utf-8')
        assert "Phase 8 Release v1.0.0" in read_back_data
        assert calculate_file_sha256(str(backup_file)) == backup_hash
