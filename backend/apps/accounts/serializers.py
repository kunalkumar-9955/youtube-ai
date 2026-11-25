from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from .models import Organization, Membership

User = get_user_model()

class OrganizationSerializer(serializers.ModelSerializer):
    member_count = serializers.IntegerField(source='memberships.count', read_only=True)

    class Meta:
        model = Organization
        fields = ['id', 'name', 'slug', 'is_active', 'member_count', 'created_at', 'updated_at']
        read_only_fields = ['id', 'slug', 'created_at', 'updated_at']

class MembershipSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    email = serializers.CharField(source='user.email', read_only=True)
    organization_name = serializers.CharField(source='organization.name', read_only=True)

    class Meta:
        model = Membership
        fields = ['id', 'user', 'username', 'email', 'organization', 'organization_name', 'role', 'can_approve_videos', 'created_at']
        read_only_fields = ['id', 'user', 'organization', 'created_at']


class MembershipUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Membership
        fields = ['role', 'can_approve_videos']

    def validate_role(self, value):
        valid_roles = [c[0] for c in Membership.ROLE_CHOICES]
        if value not in valid_roles:
            raise serializers.ValidationError(f"Invalid role '{value}'. Must be one of {valid_roles}")
        return value


class InviteMemberSerializer(serializers.Serializer):
    username_or_email = serializers.CharField(required=True)
    role = serializers.ChoiceField(choices=Membership.ROLE_CHOICES, default='EDITOR')
    can_approve_videos = serializers.BooleanField(default=False)


class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})
    organization_name = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'password', 'organization_name']
        read_only_fields = ['id']

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        password = validated_data.pop('password')
        org_name = validated_data.pop('organization_name', None)

        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data.get('email', ''),
            password=password
        )

        # Create primary tenant workspace for new user
        final_org_name = org_name.strip() if org_name and org_name.strip() else f"{user.username}'s Studio"
        org, _ = Organization.objects.get_or_create(
            name=final_org_name,
            defaults={'is_active': True}
        )

        Membership.objects.create(
            user=user,
            organization=org,
            role='OWNER',
            can_approve_videos=True
        )

        return user


class UserProfileSerializer(serializers.ModelSerializer):
    memberships = MembershipSerializer(many=True, read_only=True)

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'is_superuser', 'memberships']
