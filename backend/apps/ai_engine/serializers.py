from rest_framework import serializers
from apps.ai_engine.models import AgentPermission, AgentExecutionLog

class AgentPermissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgentPermission
        fields = [
            'id', 'agent_type', 'name', 'is_enabled', 'allowed_actions',
            'max_daily_invocations', 'daily_invocations_count',
            'requires_human_approval', 'emergency_stopped', 'emergency_stop_reason',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'daily_invocations_count', 'created_at', 'updated_at']


class AgentExecutionLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgentExecutionLog
        fields = [
            'id', 'agent_type', 'action', 'authorized', 'input_summary',
            'output_summary', 'denial_reason', 'execution_latency_ms', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']

