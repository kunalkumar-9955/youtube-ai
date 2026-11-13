from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from .models import Organization, Membership
from .serializers import OrganizationSerializer, MembershipSerializer

class OrganizationListCreateView(generics.ListCreateAPIView):
    """
    List active organizations or create a new tenant workspace.
    """
    queryset = Organization.objects.filter(is_active=True)
    serializer_class = OrganizationSerializer
    permission_classes = [AllowAny] # In development mode for easy onboarding

class OrganizationDetailView(generics.RetrieveUpdateAPIView):
    queryset = Organization.objects.all()
    serializer_class = OrganizationSerializer
    permission_classes = [AllowAny]
