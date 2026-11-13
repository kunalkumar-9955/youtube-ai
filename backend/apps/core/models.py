import uuid
from django.db import models
from django.conf import settings

class TimeStampedModel(models.Model):
    """Abstract model providing automatic timestamp tracking."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ['-created_at']


class TenantQuerySet(models.QuerySet):
    """
    Enforces tenant-scoped database operations.
    """
    def for_organization(self, organization):
        if not organization:
            return self.none()
        return self.filter(organization=organization)

    def for_user(self, user):
        if not user or not user.is_authenticated:
            return self.none()
        if user.is_superuser:
            return self.all()
        org_ids = user.memberships.values_list('organization_id', flat=True)
        return self.filter(organization_id__in=org_ids)


class TenantManager(models.Manager):
    def get_queryset(self):
        return TenantQuerySet(self.model, using=self._db)

    def for_organization(self, organization):
        return self.get_queryset().for_organization(organization)

    def for_user(self, user):
        return self.get_queryset().for_user(user)


class BaseTenantModel(TimeStampedModel):
    """
    Abstract model establishing tenant isolation across all domain models.
    Every entity belongs to an Organization and is filtered via TenantManager.
    """
    organization = models.ForeignKey(
        'accounts.Organization',
        on_delete=models.CASCADE,
        related_name="%(app_label)s_%(class)s_set",
        db_index=True,
    )

    objects = TenantManager()

    class Meta:
        abstract = True
        ordering = ['-created_at']


class AuditLog(TimeStampedModel):
    """
    Immutable audit log recording critical actions, especially human approvals.
    """
    ACTION_CHOICES = [
        ('CREATE', 'Created'),
        ('UPDATE', 'Updated'),
        ('DELETE', 'Deleted'),
        ('APPROVE', 'Approved Publication'),
        ('REJECT', 'Rejected Draft'),
        ('INVALIDATE', 'Invalidated Due to Content Modification'),
        ('EXECUTE', 'AI Execution'),
    ]

    action = models.CharField(max_length=32, choices=ACTION_CHOICES, db_index=True)
    entity_type = models.CharField(max_length=64, db_index=True)
    entity_id = models.CharField(max_length=128, db_index=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs',
    )
    details = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        verbose_name = 'Audit Log'
        verbose_name_plural = 'Audit Logs'
        ordering = ['-created_at']

    def __str__(self):
        actor_name = self.actor.username if self.actor else 'SYSTEM'
        return f"[{self.created_at:%Y-%m-%d %H:%M:%S}] {actor_name} -> {self.action} on {self.entity_type}:{self.entity_id}"
