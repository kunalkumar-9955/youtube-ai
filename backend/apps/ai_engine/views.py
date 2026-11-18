from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from apps.core.utils import get_request_organization
from apps.ai_engine.models import AgentPermission, AgentExecutionLog
from apps.ai_engine.serializers import AgentPermissionSerializer, AgentExecutionLogSerializer
from apps.ai_engine.services.agent_guard import AgentPermissionGuard

class AgentPermissionListView(generics.ListAPIView):
    serializer_class = AgentPermissionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        org = get_request_organization(self.request)
        guard = AgentPermissionGuard()
        # Bootstrap any missing agent policies
        for agent_type in AgentPermission.AGENT_TYPES:
            guard.get_or_create_policy(org, agent_type[0])
        return AgentPermission.objects.filter(organization=org)


class AgentPermissionUpdateView(generics.UpdateAPIView):
    serializer_class = AgentPermissionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        org = get_request_organization(self.request)
        return AgentPermission.objects.filter(organization=org)


class EmergencyStopAgentView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        org = get_request_organization(self.request)
        policy = get_object_or_404(AgentPermission, id=pk, organization=org)
        stop = request.data.get('emergency_stopped', True)
        reason = request.data.get('reason', 'Emergency stop engaged by administrator')

        policy.emergency_stopped = stop
        if stop:
            policy.emergency_stop_reason = reason
        else:
            policy.emergency_stop_reason = ''
        policy.save()

        return Response(AgentPermissionSerializer(policy).data, status=status.HTTP_200_OK)


class AgentExecutionLogListView(generics.ListAPIView):
    serializer_class = AgentExecutionLogSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        org = get_request_organization(self.request)
        qs = AgentExecutionLog.objects.filter(organization=org)
        agent_type = self.request.query_params.get('agent_type')
        if agent_type:
            qs = qs.filter(agent_type=agent_type)
        return qs[:100]

