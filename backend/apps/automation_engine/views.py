from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from apps.core.utils import get_request_organization
from apps.automation_engine.models import AutomationWorkflow, AutomationExecution
from apps.automation_engine.serializers import AutomationWorkflowSerializer, AutomationExecutionSerializer
from apps.automation_engine.services.workflow_orchestrator import AutomationOrchestrator

class AutomationWorkflowListCreateView(generics.ListCreateAPIView):
    serializer_class = AutomationWorkflowSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        org = get_request_organization(self.request)
        qs = AutomationWorkflow.objects.filter(organization=org).select_related('channel')
        channel_id = self.request.query_params.get('channel_id')
        if channel_id:
            qs = qs.filter(channel_id=channel_id)
        return qs

    def perform_create(self, serializer):
        org = get_request_organization(self.request)
        serializer.save(organization=org)


class AutomationWorkflowDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = AutomationWorkflowSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        org = get_request_organization(self.request)
        return AutomationWorkflow.objects.filter(organization=org)


class RunWorkflowManualView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, workflow_id):
        org = get_request_organization(self.request)
        workflow = get_object_or_404(AutomationWorkflow, id=workflow_id, organization=org)
        orchestrator = AutomationOrchestrator()
        try:
            execution = orchestrator.execute_workflow(workflow, manual=True)
            return Response(AutomationExecutionSerializer(execution).data, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class ToggleWorkflowStateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, workflow_id):
        org = get_request_organization(self.request)
        workflow = get_object_or_404(AutomationWorkflow, id=workflow_id, organization=org)
        action = request.data.get('action') # 'enable', 'disable', 'pause', 'resume'

        if action == 'enable':
            workflow.is_enabled = True
        elif action == 'disable':
            workflow.is_enabled = False
        elif action == 'pause':
            workflow.is_paused = True
        elif action == 'resume':
            workflow.is_paused = False
        else:
            return Response({'error': 'Invalid action. Must be enable, disable, pause, or resume.'}, status=status.HTTP_400_BAD_REQUEST)

        workflow.save()
        return Response(AutomationWorkflowSerializer(workflow).data, status=status.HTTP_200_OK)


class AutomationExecutionListView(generics.ListAPIView):
    serializer_class = AutomationExecutionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        org = get_request_organization(self.request)
        qs = AutomationExecution.objects.filter(organization=org).select_related('workflow')
        workflow_id = self.request.query_params.get('workflow_id')
        if workflow_id:
            qs = qs.filter(workflow_id=workflow_id)
        return qs

