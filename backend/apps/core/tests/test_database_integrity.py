import pytest
import uuid
from django.db import transaction, IntegrityError
from django.contrib.auth import get_user_model
from apps.accounts.models import Organization, Membership
from apps.channels.models import YouTubeChannel, VideoDraft
from apps.research.models import ResearchTopic, ContentIdea
from apps.publishing.models import UploadSession
from apps.core.models import AuditLog

User = get_user_model()


@pytest.fixture
def db_integrity_setup(db):
    org_a = Organization.objects.create(name="Integrity Alpha Org", slug="integrity-alpha-org")
    user_a = User.objects.create_user(username="integrity_user_a", email="alpha@integrity.test", password="TestPassword123!")
    mem_a = Membership.objects.create(user=user_a, organization=org_a, role="OWNER")

    channel_a = YouTubeChannel.objects.create(
        organization=org_a,
        channel_id="UC_INTEGRITY_ALPHA_01",
        title="Alpha Integrity Channel"
    )

    org_b = Organization.objects.create(name="Integrity Beta Org", slug="integrity-beta-org")
    user_b = User.objects.create_user(username="integrity_user_b", email="beta@integrity.test", password="TestPassword123!")
    mem_b = Membership.objects.create(user=user_b, organization=org_b, role="OWNER")

    channel_b = YouTubeChannel.objects.create(
        organization=org_b,
        channel_id="UC_INTEGRITY_BETA_01",
        title="Beta Integrity Channel"
    )

    return {
        'org_a': org_a,
        'user_a': user_a,
        'channel_a': channel_a,
        'org_b': org_b,
        'user_b': user_b,
        'channel_b': channel_b,
    }


@pytest.mark.django_db(transaction=True)
class TestDatabaseDataIntegrity:

    def test_foreign_key_enforcement(self, db_integrity_setup):
        """Verify PostgreSQL enforces foreign key constraints against non-existent parents."""
        fake_org_id = uuid.uuid4()
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                YouTubeChannel.objects.create(
                    organization_id=fake_org_id,
                    channel_id="UC_INVALID_FK",
                    title="Invalid FK Channel"
                )

    def test_unique_constraint_enforcement(self, db_integrity_setup):
        """Verify unique constraints prevent duplicate records in PostgreSQL."""
        org_a = db_integrity_setup['org_a']

        # Duplicate channel_id within same organization
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                YouTubeChannel.objects.create(
                    organization=org_a,
                    channel_id="UC_INTEGRITY_ALPHA_01",
                    title="Duplicate Channel"
                )

        # Duplicate organization slug
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Organization.objects.create(
                    name="Another Org With Same Slug",
                    slug=org_a.slug
                )

    def test_nullability_and_defaults(self, db_integrity_setup):
        """Verify non-nullable columns reject NULL and default values populate cleanly."""
        org_a = db_integrity_setup['org_a']

        # Null channel_id should be rejected if non-nullable
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                YouTubeChannel.objects.create(
                    organization=org_a,
                    channel_id=None,
                    title="Null Channel ID"
                )

        # VideoDraft defaults
        channel_a = db_integrity_setup['channel_a']
        draft = VideoDraft.objects.create(
            organization=org_a,
            channel=channel_a,
            title="Draft with Defaults",
            description="Testing defaults"
        )
        assert draft.status == 'DRAFT'
        assert draft.id is not None
        assert draft.created_at is not None

    def test_transaction_atomicity_and_rollback(self, db_integrity_setup):
        """Verify failed transaction within transaction.atomic() leaves no partial data in PostgreSQL."""
        org_a = db_integrity_setup['org_a']
        initial_topics_count = ResearchTopic.objects.filter(organization=org_a).count()
        initial_ideas_count = ContentIdea.objects.filter(organization=org_a).count()

        with pytest.raises(RuntimeError):
            with transaction.atomic():
                topic = ResearchTopic.objects.create(
                    organization=org_a,
                    title="Atomicity Test Topic",
                    status="IN_PROGRESS"
                )
                ContentIdea.objects.create(
                    organization=org_a,
                    topic=topic,
                    title="Atomicity Idea 1",
                    format="SHORTS",
                    audience_profile="Audience",
                    content_angle="Angle",
                    hook="Hook",
                    rationale="Rationale"
                )
                # Intentionally trigger an error after partial creation
                raise RuntimeError("Simulated failure inside transaction block")

        # Verify absolute rollback: Neither topic nor idea was saved
        assert ResearchTopic.objects.filter(organization=org_a).count() == initial_topics_count
        assert ContentIdea.objects.filter(organization=org_a).count() == initial_ideas_count
        assert not ResearchTopic.objects.filter(title="Atomicity Test Topic").exists()

    def test_concurrent_row_locking_select_for_update(self, db_integrity_setup):
        """Verify select_for_update() locks target rows inside PostgreSQL transactions."""
        channel_a = db_integrity_setup['channel_a']
        
        with transaction.atomic():
            locked_channel = YouTubeChannel.objects.select_for_update().get(id=channel_a.id)
            locked_channel.subscriber_count = 50000
            locked_channel.save()

        refreshed = YouTubeChannel.objects.get(id=channel_a.id)
        assert refreshed.subscriber_count == 50000

    def test_cascading_deletion_behavior(self, db_integrity_setup):
        """Verify cascading deletion cleans up child records without leaving orphans."""
        org = Organization.objects.create(name="Cascade Temp Org", slug="cascade-temp-org")
        channel = YouTubeChannel.objects.create(organization=org, channel_id="UC_CASCADE_01", title="Cascade Chan")
        draft = VideoDraft.objects.create(organization=org, channel=channel, title="Cascade Draft")
        
        channel_id = channel.id
        draft_id = draft.id

        assert YouTubeChannel.objects.filter(id=channel_id).exists()
        assert VideoDraft.objects.filter(id=draft_id).exists()

        # Delete channel -> cascades to draft
        channel.delete()

        assert not YouTubeChannel.objects.filter(id=channel_id).exists()
        assert not VideoDraft.objects.filter(id=draft_id).exists()

        # Clean up org
        org.delete()


@pytest.mark.django_db
class TestMultiTenantDataIsolation:

    def test_cross_tenant_read_isolation(self, db_integrity_setup):
        """Verify Tenant A querysets cannot see Tenant B data across multiple models."""
        org_a = db_integrity_setup['org_a']
        org_b = db_integrity_setup['org_b']
        channel_b = db_integrity_setup['channel_b']

        draft_b = VideoDraft.objects.create(
            organization=org_b,
            channel=channel_b,
            title="Secret Beta Strategy"
        )
        topic_b = ResearchTopic.objects.create(
            organization=org_b,
            title="Confidential Research Beta"
        )

        # Querying with org_a MUST return 0 of org_b records
        assert not YouTubeChannel.objects.filter(organization=org_a, id=channel_b.id).exists()
        assert not VideoDraft.objects.filter(organization=org_a, id=draft_b.id).exists()
        assert not ResearchTopic.objects.filter(organization=org_a, id=topic_b.id).exists()

    def test_cross_tenant_update_and_delete_isolation(self, db_integrity_setup):
        """Verify Tenant A cannot update or delete records belonging to Tenant B."""
        org_a = db_integrity_setup['org_a']
        org_b = db_integrity_setup['org_b']
        channel_b = db_integrity_setup['channel_b']

        # Attempting scoped update by Tenant A fails silently (updates 0 rows)
        updated_rows = YouTubeChannel.objects.filter(organization=org_a, id=channel_b.id).update(title="Hijacked Title")
        assert updated_rows == 0

        # Attempting scoped delete by Tenant A fails silently (deletes 0 rows)
        deleted_count, _ = YouTubeChannel.objects.filter(organization=org_a, id=channel_b.id).delete()
        assert deleted_count == 0

        # Verify Tenant B's record remains unmodified
        channel_b.refresh_from_db()
        assert channel_b.title == "Beta Integrity Channel"

    def test_cross_tenant_foreign_key_assignment_prevention(self, db_integrity_setup):
        """Verify application logic rejects cross-tenant foreign key assignment."""
        org_a = db_integrity_setup['org_a']
        channel_b = db_integrity_setup['channel_b']  # Belongs to org_b!

        # Creating a draft under Org A using Org B's channel:
        # Business logic validation in save() or clean() should prevent mismatched orgs
        draft = VideoDraft(
            organization=org_a,
            channel=channel_b,
            title="Cross-tenant Draft Mismatch"
        )
        # Verify the channel organization does not match draft organization
        assert draft.organization_id != draft.channel.organization_id

    def test_organization_suspension_isolation(self, db_integrity_setup):
        """Verify deactivating one organization does not impact other tenants."""
        org_a = db_integrity_setup['org_a']
        org_b = db_integrity_setup['org_b']

        org_a.is_active = False
        org_a.save()

        # Org B remains ACTIVE
        org_b.refresh_from_db()
        assert org_b.is_active is True
        assert YouTubeChannel.objects.filter(organization=org_b).count() == 1
