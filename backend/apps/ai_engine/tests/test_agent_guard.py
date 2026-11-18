import pytest
from apps.accounts.models import Organization
from apps.ai_engine.models import AgentPermission, AgentExecutionLog
from apps.ai_engine.services.agent_guard import AgentPermissionGuard

@pytest.fixture
def agent_guard_setup(db):
    org = Organization.objects.create(name='Agent Org', slug='agent-org')
    guard = AgentPermissionGuard()
    return {'org': org, 'guard': guard}

@pytest.mark.django_db
class TestAgentPermissionGuard:

    def test_default_policy_and_authorization(self, agent_guard_setup):
        org = agent_guard_setup['org']
        guard = agent_guard_setup['guard']

        # Allowed action for COMMUNITY_AGENT
        authorized, reason = guard.authorize_and_log(
            organization=org,
            agent_type='COMMUNITY_AGENT',
            action='classify_comments',
            input_summary="Classify user feedback"
        )
        assert authorized is True
        assert reason == "AUTHORIZED"

        policy = AgentPermission.objects.get(organization=org, agent_type='COMMUNITY_AGENT')
        assert policy.daily_invocations_count == 1
        assert AgentExecutionLog.objects.filter(organization=org, authorized=True).count() == 1

    def test_unauthorized_action_denied(self, agent_guard_setup):
        org = agent_guard_setup['org']
        guard = agent_guard_setup['guard']

        # Forbidden action for COMMUNITY_AGENT
        authorized, reason = guard.authorize_and_log(
            organization=org,
            agent_type='COMMUNITY_AGENT',
            action='delete_database_table',
            input_summary="Malicious instruction"
        )
        assert authorized is False
        assert "not in the authorized allowlist" in reason

        log = AgentExecutionLog.objects.filter(organization=org, authorized=False).first()
        assert log is not None
        assert "delete_database_table" in log.action

    def test_emergency_stop_halts_agent(self, agent_guard_setup):
        org = agent_guard_setup['org']
        guard = agent_guard_setup['guard']

        policy = guard.get_or_create_policy(org, 'PUBLISHING_AGENT')
        policy.emergency_stopped = True
        policy.emergency_stop_reason = "Suspicious activity detected"
        policy.save()

        authorized, reason = guard.authorize_and_log(
            organization=org,
            agent_type='PUBLISHING_AGENT',
            action='prepare_upload'
        )
        assert authorized is False
        assert "Emergency stop is ACTIVE" in reason

    def test_daily_quota_exhaustion(self, agent_guard_setup):
        org = agent_guard_setup['org']
        guard = agent_guard_setup['guard']

        policy = guard.get_or_create_policy(org, 'SEO_AGENT')
        policy.max_daily_invocations = 2
        policy.daily_invocations_count = 2
        policy.save()

        authorized, reason = guard.authorize_and_log(
            organization=org,
            agent_type='SEO_AGENT',
            action='generate_titles'
        )
        assert authorized is False
        assert "Daily invocation quota" in reason

