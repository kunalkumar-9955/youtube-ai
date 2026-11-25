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
from apps.channel_intelligence.services.channel_analyzer import ChannelIntelligenceEngine
from apps.channel_intelligence.services.content_evaluator import ContentPerformanceIntelligence
from apps.channel_intelligence.services.topic_discovery_engine import IntelligentTopicDiscoveryEngine
from apps.channel_intelligence.services.strategy_optimizer import StrategyOptimizationEngine
from apps.channel_intelligence.services.publishing_time_analyzer import PublishingTimeIntelligence
from apps.channel_intelligence.services.learning_engine import AutonomousLearningEngine
from apps.channel_intelligence.models import TopicOpportunity, RecommendationOutcome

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
            elif w_type == 'CONTENT_OPPORTUNITY_DISCOVERY':
                self._run_content_opportunity_discovery(workflow, execution)
            elif w_type == 'PERFORMANCE_IMPROVEMENT':
                self._run_performance_improvement(workflow, execution)
            elif w_type == 'AUDIENCE_FEEDBACK_INTELLIGENCE':
                self._run_audience_feedback_intelligence(workflow, execution)
            elif w_type == 'RECOMMENDATION_EVALUATION':
                self._run_recommendation_evaluation(workflow, execution)
            elif w_type == 'MONTHLY_STRATEGY_REVIEW':
                self._run_monthly_strategy_review(workflow, execution)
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

        # Step 1: Channel diagnostic report
        channel_engine = ChannelIntelligenceEngine()
        report = channel_engine.generate_report(channel=channel, reporting_period_days=28)
        execution.log_step("GENERATE_INTELLIGENCE_REPORT", "COMPLETED", {
            'report_id': str(report.id),
            'views': report.total_views,
            'subscribers': report.subscriber_gain,
            'data_origin': report.data_origin
        })

        # Step 2: Optimal publishing windows
        pub_engine = PublishingTimeIntelligence()
        windows = pub_engine.analyze_publishing_windows(channel)
        execution.log_step("CALCULATE_PUBLISHING_WINDOWS", "COMPLETED", {
            'recommendation_count': len(windows.get('recommended_windows', []))
        })

        # Step 3: Audience sentiment and demand signals
        sentiment_analyzer = AudienceSentimentAnalyzer()
        insight = sentiment_analyzer.analyze_channel_sentiment(channel, timeframe_days=7)
        execution.log_step("ANALYZE_SENTIMENT", "COMPLETED", {
            'sample_size': insight.sample_size,
            'positive_pct': insight.positive_percentage
        })

        execution.items_processed = 1

        # Step 4: Notify authorized user
        UserNotification.objects.create(
            organization=workflow.organization,
            channel=channel,
            category='ANALYTICS_REPORT',
            priority='NORMAL',
            title=f"Weekly Channel Intelligence Ready for {channel.title}",
            message=f"Views: {report.total_views:,} | Avg Retention: {report.avg_retention_rate:.1f}% | Provenance: {report.data_origin}",
            action_url='/intelligence'
        )

    def _run_content_opportunity_discovery(self, workflow: AutomationWorkflow, execution: AutomationExecution):
        channel = workflow.channel
        if not channel:
            raise ValueError("Content Opportunity Discovery requires a designated channel.")

        discovery_engine = IntelligentTopicDiscoveryEngine()
        opportunities = discovery_engine.discover_opportunities(channel=channel, limit=5)
        high_score_count = sum(1 for o in opportunities if o.opportunity_score >= 70.0)

        execution.log_step("DISCOVER_TOPIC_OPPORTUNITIES", "COMPLETED", {
            'total_opportunities': len(opportunities),
            'high_score_count': high_score_count,
            'titles': [o.title for o in opportunities[:3]]
        })
        execution.items_processed = len(opportunities)

        if high_score_count > 0:
            execution.requires_human_attention = True
            execution.human_attention_reason = f"{high_score_count} high-conviction content opportunities discovered."
            UserNotification.objects.create(
                organization=workflow.organization,
                channel=channel,
                category='CONTENT_OPPORTUNITY',
                priority='NORMAL',
                title=f"{high_score_count} Content Opportunities Surfaced for {channel.title}",
                message=f"Autonomous intelligence identified {high_score_count} high-demand content gaps ready for review.",
                action_url='/intelligence'
            )

    def _run_performance_improvement(self, workflow: AutomationWorkflow, execution: AutomationExecution):
        channel = workflow.channel
        if not channel:
            raise ValueError("Performance Improvement requires a designated channel.")

        evaluator = ContentPerformanceIntelligence()
        analysis = evaluator.analyze_video(channel=channel, title=f"{channel.title} Core Tutorial Benchmark")

        execution.log_step("ANALYZE_VIDEO_PERFORMANCE", "COMPLETED", {
            'analysis_id': str(analysis.id),
            'video_title': analysis.video_title,
            'retention_rate': float(analysis.average_retention_rate),
            'hook_retention_rate': float(analysis.hook_retention_rate),
            'drop_off_reason': analysis.primary_drop_off_reason
        })
        execution.items_processed = 1

        if analysis.hook_retention_rate < 50.0:
            execution.requires_human_attention = True
            execution.human_attention_reason = f"Hook drop-off rate of {analysis.hook_retention_rate}% requires opening adjustment."
            UserNotification.objects.create(
                organization=workflow.organization,
                channel=channel,
                category='PERFORMANCE_ALERT',
                priority='HIGH',
                title=f"Retention Alert for {channel.title}",
                message=f"Early viewer drop-off detected: {analysis.primary_drop_off_reason}",
                action_url='/intelligence'
            )

    def _run_audience_feedback_intelligence(self, workflow: AutomationWorkflow, execution: AutomationExecution):
        channel = workflow.channel
        if not channel:
            raise ValueError("Audience Feedback Intelligence requires a designated channel.")

        sentiment_analyzer = AudienceSentimentAnalyzer()
        insight = sentiment_analyzer.analyze_channel_sentiment(channel, timeframe_days=14)

        faq_service = FAQClusteringService()
        faqs = faq_service.cluster_channel_questions(channel)

        demand_service = ContentDemandService()
        signals = demand_service.analyze_demand_signals(channel)

        execution.log_step("ANALYZE_AUDIENCE_FEEDBACK", "COMPLETED", {
            'sentiment_positive_pct': insight.positive_percentage,
            'faq_clusters_count': len(faqs),
            'demand_signals_count': len(signals)
        })
        execution.items_processed = len(faqs) + len(signals)

        UserNotification.objects.create(
            organization=workflow.organization,
            channel=channel,
            category='ANALYTICS_REPORT',
            priority='NORMAL',
            title=f"Audience Feedback Digest for {channel.title}",
            message=f"{len(faqs)} FAQ clusters and {len(signals)} demand signals identified from audience feedback.",
            action_url='/audience'
        )

    def _run_recommendation_evaluation(self, workflow: AutomationWorkflow, execution: AutomationExecution):
        channel = workflow.channel
        if not channel:
            raise ValueError("Recommendation Evaluation requires a designated channel.")

        learning_engine = AutonomousLearningEngine()
        pending_outcomes = RecommendationOutcome.objects.filter(
            channel=channel,
            organization=workflow.organization,
            measured_outcome='INCONCLUSIVE'
        )[:10]

        evaluated_count = 0
        for out in pending_outcomes:
            evaluated = learning_engine.evaluate_recommendation_outcome(out.recommendation_id)
            if evaluated.measured_outcome != 'INCONCLUSIVE':
                evaluated_count += 1

        # Adjust weights if sufficient samples exist
        adjustments = learning_engine.update_adaptive_weights(channel)

        execution.log_step("EVALUATE_RECOMMENDATION_OUTCOMES", "COMPLETED", {
            'pending_checked': len(pending_outcomes),
            'evaluated_count': evaluated_count,
            'weights_adjusted': len(adjustments)
        })
        execution.items_processed = evaluated_count

        if evaluated_count > 0:
            UserNotification.objects.create(
                organization=workflow.organization,
                channel=channel,
                category='LEARNING_UPDATE',
                priority='NORMAL',
                title=f"Closed-Loop Outcomes Evaluated for {channel.title}",
                message=f"Evaluated {evaluated_count} recommendation outcomes. Adaptive scoring weights updated.",
                action_url='/intelligence'
            )

    def _run_monthly_strategy_review(self, workflow: AutomationWorkflow, execution: AutomationExecution):
        channel = workflow.channel
        if not channel:
            raise ValueError("Monthly Strategy Review requires a designated channel.")

        optimizer = StrategyOptimizationEngine()
        recommendations = optimizer.generate_strategy_recommendations(channel=channel)

        execution.log_step("GENERATE_MONTHLY_STRATEGY", "COMPLETED", {
            'recommendations_count': len(recommendations),
            'strategy_titles': [r.title for r in recommendations]
        })
        execution.items_processed = len(recommendations)

        UserNotification.objects.create(
            organization=workflow.organization,
            channel=channel,
            category='STRATEGY_REVIEW',
            priority='NORMAL',
            title=f"Monthly Strategic Review Ready for {channel.title}",
            message=f"{len(recommendations)} strategic recommendations and series plans developed for upcoming cycle.",
            action_url='/intelligence'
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

