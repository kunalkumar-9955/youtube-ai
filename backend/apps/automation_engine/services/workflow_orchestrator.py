import logging
from typing import Dict, Any, Optional
from django.utils import timezone
from datetime import timedelta
from apps.automation_engine.models import AutomationWorkflow, AutomationExecution
from apps.community_manager.services.comment_collector import CommentCollectionService
from apps.community_manager.services.comment_classifier import CommentClassificationService
from apps.community_manager.services.reply_generator import SmartReplyGeneratorService
from apps.community_manager.models import CommunityComment
from apps.audience_intelligence.services.sentiment_analyzer import AudienceSentimentAnalyzer
from apps.audience_intelligence.services.faq_clustering_service import FAQClusteringService
from apps.audience_intelligence.services.content_demand_service import ContentDemandService
from apps.channels.models import VideoDraft
from apps.publishing.services.approval_gateway import HumanApprovalGateway
from apps.notifications.models import UserNotification

logger = logging.getLogger(__name__)

class AutomationOrchestrator:
    """
    Central execution engine for user-configured recurring workflows.
    Guarantees concurrency locks, idempotency, step audit traces,
    and affirmative human approval gates.
    """

    def execute_workflow(self, workflow: AutomationWorkflow, manual: bool = False) -> AutomationExecution:
        """
        Executes a workflow instance with execution locking and error boundaries.
        """
        if not workflow.is_enabled and not manual:
            raise ValueError(f"Workflow '{workflow.name}' is currently disabled.")

        if workflow.is_paused and not manual:
            raise ValueError(f"Workflow '{workflow.name}' is currently paused.")

        if workflow.execution_lock:
            raise RuntimeError(f"Workflow '{workflow.name}' is currently running (execution lock active).")

        # Acquire lock
        workflow.execution_lock = True
        workflow.save(update_fields=['execution_lock'])

        execution = AutomationExecution.objects.create(
            organization=workflow.organization,
            workflow=workflow,
            status='RUNNING'
        )

        try:
            w_type = workflow.workflow_type
            if w_type == 'DAILY_COMMUNITY_REVIEW':
                self._run_daily_community_review(workflow, execution)
            elif w_type == 'WEEKLY_CHANNEL_INTELLIGENCE':
                self._run_weekly_channel_intelligence(workflow, execution)
            elif w_type == 'CONTENT_PRODUCTION_ASSIST':
                self._run_content_production_assist(workflow, execution)
            elif w_type == 'PUBLISHING_READINESS':
                self._run_publishing_readiness(workflow, execution)
            else:
                raise ValueError(f"Unknown workflow type: {w_type}")

            execution.status = 'SUCCESS'
            execution.completed_at = timezone.now()
            execution.save()

            workflow.last_run_at = timezone.now()
            workflow.next_run_at = timezone.now() + timedelta(hours=workflow.schedule_interval_hours)
            workflow.save(update_fields=['last_run_at', 'next_run_at'])

        except Exception as e:
            logger.error("Workflow %s execution failed: %s", workflow.id, str(e))
            execution.status = 'FAILED'
            execution.error_message = str(e)
            execution.completed_at = timezone.now()
            execution.save()

        finally:
            workflow.execution_lock = False
            workflow.save(update_fields=['execution_lock'])

        return execution

    def _run_daily_community_review(self, workflow: AutomationWorkflow, execution: AutomationExecution):
        channel = workflow.channel
        if not channel:
            raise ValueError("Daily Community Review requires a designated channel.")

        # Step 1: Collect comments
        collector = CommentCollectionService()
        col_res = collector.collect_channel_comments(channel, max_results=10)
        execution.log_step("COLLECT_COMMENTS", "COMPLETED", col_res)

        # Step 2: Classify unclassified comments
        classifier = CommentClassificationService()
        generator = SmartReplyGeneratorService()
        unclassified = CommunityComment.objects.filter(
            channel=channel,
            organization=workflow.organization,
            classification__isnull=True
        )[:10]

        questions_count = 0
        replies_created = 0
        for comm in unclassified:
            clf = classifier.classify_comment(comm)
            if clf.category in ['QUESTION', 'SUGGESTION']:
                questions_count += 1
                drafts = generator.generate_reply_candidates(comm)
                replies_created += len(drafts)

        execution.log_step("CLASSIFY_AND_DRAFT_REPLIES", "COMPLETED", {
            'comments_evaluated': len(unclassified),
            'actionable_comments': questions_count,
            'reply_drafts_generated': replies_created
        })
        execution.items_processed = len(unclassified)

        # Step 3: Trigger in-app notification if replies ready for human approval
        if replies_created > 0:
            execution.requires_human_attention = True
            execution.human_attention_reason = f"{replies_created} reply drafts prepared for human review."
            UserNotification.objects.create(
                organization=workflow.organization,
                channel=channel,
                category='REPLY_SUGGESTION_READY',
                priority='NORMAL',
                title=f"{replies_created} Reply Drafts Ready For Review",
                message=f"Autonomous review prepared {replies_created} contextual replies for channel '{channel.title}'.",
                action_url='/community'
            )

    def _run_weekly_channel_intelligence(self, workflow: AutomationWorkflow, execution: AutomationExecution):
        channel = workflow.channel
        if not channel:
            raise ValueError("Weekly Channel Intelligence requires a designated channel.")

        # Step 1: Sentiment analysis
        sentiment_analyzer = AudienceSentimentAnalyzer()
        insight = sentiment_analyzer.analyze_channel_sentiment(channel, timeframe_days=7)
        execution.log_step("ANALYZE_SENTIMENT", "COMPLETED", {
            'sample_size': insight.sample_size,
            'positive_pct': insight.positive_percentage
        })

        # Step 2: FAQ clustering
        faq_service = FAQClusteringService()
        faqs = faq_service.cluster_channel_questions(channel)
        execution.log_step("CLUSTER_FAQS", "COMPLETED", {'faqs_detected': len(faqs)})

        # Step 3: Demand signals
        demand_service = ContentDemandService()
        signals = demand_service.analyze_demand_signals(channel)
        execution.log_step("EXTRACT_DEMAND_SIGNALS", "COMPLETED", {'signals_extracted': len(signals)})

        execution.items_processed = len(faqs) + len(signals)

        # Step 4: Notify authorized user
        UserNotification.objects.create(
            organization=workflow.organization,
            channel=channel,
            category='ANALYTICS_REPORT',
            priority='NORMAL',
            title=f"Weekly Audience Intelligence Ready for {channel.title}",
            message=f"Sentiment: {insight.positive_percentage}% Positive. {len(faqs)} FAQs and {len(signals)} new topic demand signals surfaced.",
            action_url='/audience'
        )

    def _run_content_production_assist(self, workflow: AutomationWorkflow, execution: AutomationExecution):
        channel = workflow.channel
        org = workflow.organization

        # Check for VideoDrafts ready for review
        pending_review = VideoDraft.objects.filter(
            organization=org,
            status='DRAFT'
        ).count()

        execution.log_step("INSPECT_PRODUCTION_PIPELINE", "COMPLETED", {
            'pending_drafts_count': pending_review
        })
        execution.items_processed = pending_review

        if pending_review > 0:
            execution.requires_human_attention = True
            execution.human_attention_reason = f"{pending_review} video drafts require reviewer sign-off."
            UserNotification.objects.create(
                organization=org,
                channel=channel,
                category='APPROVAL_REQUIRED',
                priority='HIGH',
                title=f"{pending_review} Drafts Awaiting Human Approval",
                message="Video drafts have completed automated production and require human sign-off before scheduling.",
                action_url='/approvals'
            )

    def _run_publishing_readiness(self, workflow: AutomationWorkflow, execution: AutomationExecution):
        channel = workflow.channel
        org = workflow.organization
        gateway = HumanApprovalGateway()

        approved_drafts = VideoDraft.objects.filter(
            organization=org,
            status='APPROVED'
        )
        if channel:
            approved_drafts = approved_drafts.filter(channel=channel)

        ready_count = 0
        blocked_count = 0
        check_details = []

        for draft in approved_drafts:
            is_safe, reason = gateway.verify_upload_safety(draft)
            check_details.append({
                'draft_id': str(draft.id),
                'title': draft.title,
                'is_safe': is_safe,
                'reason': reason
            })
            if is_safe:
                ready_count += 1
            else:
                blocked_count += 1

        execution.log_step("VERIFY_PUBLISHING_READINESS", "COMPLETED", {
            'approved_drafts_checked': len(check_details),
            'verified_ready_count': ready_count,
            'blocked_count': blocked_count,
            'results': check_details
        })
        execution.items_processed = len(check_details)

        if ready_count > 0:
            UserNotification.objects.create(
                organization=org,
                channel=channel,
                category='PUBLISHING_READINESS',
                priority='HIGH',
                title=f"{ready_count} Videos Verified Ready For Upload",
                message=f"Pre-flight verification passed for {ready_count} videos with valid cryptographic hash bindings.",
                action_url='/publishing'
            )

