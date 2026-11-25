from rest_framework import serializers
from .models import TaskExecution, SystemIncident, AuditLog

class TaskExecutionSerializer(serializers.ModelSerializer):
    initiated_by_username = serializers.CharField(source='initiated_by.username', read_only=True)
    organization_name = serializers.CharField(source='organization.name', read_only=True)

    class Meta:
        model = TaskExecution
        fields = [
            'id', 'task_id', 'organization', 'organization_name', 'task_type',
            'status', 'initiated_by', 'initiated_by_username', 'started_at',
            'completed_at', 'retry_count', 'max_retries', 'progress_percent',
            'duration_sec', 'error_summary', 'is_stuck', 'is_retryable',
            'metadata', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class SystemIncidentSerializer(serializers.ModelSerializer):
    resolved_by_username = serializers.CharField(source='resolved_by.username', read_only=True)
    organization_name = serializers.CharField(source='organization.name', read_only=True)

    class Meta:
        model = SystemIncident
        fields = [
            'id', 'organization', 'organization_name', 'severity', 'category',
            'title', 'description', 'status', 'component', 'resolved_by',
            'resolved_by_username', 'resolved_at', 'resolution_notes',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class AuditLogSerializer(serializers.ModelSerializer):
    actor_username = serializers.CharField(source='actor.username', read_only=True)

    class Meta:
        model = AuditLog
        fields = ['id', 'action', 'entity_type', 'entity_id', 'actor', 'actor_username', 'details', 'ip_address', 'created_at']
        read_only_fields = ['id', 'created_at']

