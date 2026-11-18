from rest_framework import serializers
from apps.automation_engine.models import AutomationWorkflow, AutomationExecution

class AutomationExecutionSerializer(serializers.ModelSerializer):
    workflow_name = serializers.CharField(source='workflow.name', read_only=True)

    class Meta:
        model = AutomationExecution
        fields = [
            'id', 'execution_id', 'workflow', 'workflow_name', 'status',
            'started_at', 'completed_at', 'step_logs', 'error_message',
            'items_processed', 'requires_human_attention', 'human_attention_reason'
        ]
        read_only_fields = ['id', 'execution_id', 'started_at', 'completed_at', 'step_logs']


class AutomationWorkflowSerializer(serializers.ModelSerializer):
    latest_execution = serializers.SerializerMethodField()
    channel_title = serializers.CharField(source='channel.title', read_only=True)

    class Meta:
        model = AutomationWorkflow
        fields = [
            'id', 'channel', 'channel_title', 'workflow_type', 'name', 'description',
            'is_enabled', 'is_paused', 'schedule_interval_hours', 'retry_limit',
            'execution_lock', 'last_run_at', 'next_run_at', 'config',
            'latest_execution', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'execution_lock', 'last_run_at', 'next_run_at']

    def get_latest_execution(self, obj):
        latest = obj.executions.first()
        if latest:
            return AutomationExecutionSerializer(latest).data
        return None

