import time
import logging
from typing import Tuple, Dict, Any, Optional
from apps.accounts.models import Organization
from apps.ai_engine.models import AgentPermission, AgentExecutionLog

logger = logging.getLogger(__name__)

class AgentPermissionGuard:
    """
    Central gatekeeper enforcing server-side authorization on all AI agent invocations.
    Guarantees action allowlists, tenant isolation, daily quotas, and instant emergency stop.
    Every agent action must be validated through this guard prior to execution.
    """

    DEFAULT_ALLOWLISTS = {
        'RESEARCH_AGENT': ['read_public_metadata', 'analyze_channel_metrics', 'generate_research_reports'],
        'SEO_AGENT': ['generate_titles', 'generate_descriptions', 'generate_tags', 'score_metadata'],
        'COMMUNITY_AGENT': ['read_permitted_comments', 'classify_comments', 'generate_reply_draft'],
        'ANALYTICS_AGENT': ['read_authorized_analytics', 'generate_reports', 'recommend_strategies'],
        'PUBLISHING_AGENT': ['prepare_upload', 'validate_approval', 'execute_authorized_publish'],
        'AUTOMATION_SUPERVISOR': ['coordinate_workflows', 'trigger_permitted_jobs', 'read_system_status'],
    }

    def get_or_create_policy(self, organization: Organization, agent_type: str) -> AgentPermission:
        """
        Retrieves or bootstraps default permission policy for an agent within a tenant.
        """
        policy, created = AgentPermission.objects.get_or_create(
            organization=organization,
            agent_type=agent_type,
            defaults={
                'name': dict(AgentPermission.AGENT_TYPES).get(agent_type, agent_type),
                'is_enabled': True,
                'allowed_actions': self.DEFAULT_ALLOWLISTS.get(agent_type, []),
                'max_daily_invocations': 500,
                'daily_invocations_count': 0,
                'requires_human_approval': True,
                'emergency_stopped': False
            }
        )
        return policy

    def authorize_and_log(
        self,
        organization: Organization,
        agent_type: str,
        action: str,
        input_summary: str = "",
        latency_ms: float = 0.0
    ) -> Tuple[bool, str]:
        """
        Server-side validation before an agent executes any action.
        Returns (is_authorized, reason).
        """
        policy = self.get_or_create_policy(organization, agent_type)

        # 1. Emergency stop check
        if policy.emergency_stopped:
            denial = f"Emergency stop is ACTIVE for agent '{agent_type}'. All actions halted."
            self._log_execution(organization, agent_type, action, False, input_summary, "", denial, latency_ms)
            return False, denial

        # 2. Enabled check
        if not policy.is_enabled:
            denial = f"Agent '{agent_type}' is disabled by organizational policy."
            self._log_execution(organization, agent_type, action, False, input_summary, "", denial, latency_ms)
            return False, denial

        # 3. Action allowlist check
        if action not in policy.allowed_actions:
            denial = f"Action '{action}' is not in the authorized allowlist for '{agent_type}'."
            self._log_execution(organization, agent_type, action, False, input_summary, "", denial, latency_ms)
            return False, denial

        # 4. Daily invocation quota check
        if policy.daily_invocations_count >= policy.max_daily_invocations:
            denial = f"Daily invocation quota ({policy.max_daily_invocations}) exhausted for '{agent_type}'."
            self._log_execution(organization, agent_type, action, False, input_summary, "", denial, latency_ms)
            return False, denial

        # Increment quota count
        policy.daily_invocations_count += 1
        policy.save(update_fields=['daily_invocations_count'])

        # Log authorized execution
        self._log_execution(organization, agent_type, action, True, input_summary, "Action permitted", "", latency_ms)
        return True, "AUTHORIZED"

    def _log_execution(
        self,
        org: Organization,
        agent_type: str,
        action: str,
        authorized: bool,
        input_sum: str,
        output_sum: str,
        denial: str,
        latency_ms: float
    ):
        AgentExecutionLog.objects.create(
            organization=org,
            agent_type=agent_type,
            action=action,
            authorized=authorized,
            input_summary=input_sum[:500],
            output_summary=output_sum[:500],
            denial_reason=denial,
            execution_latency_ms=latency_ms
        )

