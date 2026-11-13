# TubePilot AI — System Architecture Specification

## 1. System Overview

TubePilot AI is an autonomous, local-first YouTube channel automation and management platform engineered to operate at ₹0 recurring software cost. The system is designed to support single or multiple YouTube channels owned by one or multiple teams (multi-tenancy) while guaranteeing that no automated action publishes content without explicit human confirmation.

```
       +-------------------------------------------------------+
       |             Next.js 15+ Frontend (TypeScript)         |
       |  - Real-time Analytics & Dashboard                    |
       |  - Human Approval Gateway (Action Required Center)    |
       |  - Channel Management & Video Planner                 |
       +---------------------------+---------------------------+
                                   | REST API (JSON / JWT)
                                   v
       +-------------------------------------------------------+
       |             Django 6.0+ REST Framework Backend         |
       |  - API Gateway / Auth (SimpleJWT)                     |
       |  - apps.core (Health, BaseTenantModel, Audit Logging) |
       |  - apps.accounts (Organizations, User Profiles, Roles)|
       |  - apps.channels (Channel profiles, OAuth, Metadata)  |
       +---------------------------+---------------------------+
                                   |
              +--------------------+--------------------+
              |                                         |
              v                                         v
+-----------------------------+       +-----------------------------+
|    Database Storage Layer   |       |   Background & AI Pipelines |
|  - PostgreSQL 18+ (Default) |       |  - Celery 5.6+ Workers      |
|  - pgvector (Vector search) |       |  - Redis 7+ Cache & Queue   |
|  - SQLite (Dev/Test Fallback|       |  - Ollama (Local LLM)       |
+-----------------------------+       |  - FFmpeg (Video assembly)  |
                                      +-----------------------------+
```

---

## 2. Multi-Tenancy & Channel Isolation Model

Multi-tenancy is enforced using the **Shared Database, Isolated Schema / Tenant Key** pattern:

- **Organization**: The top-level billing/administrative boundary.
- **TenantAwareModel**: Abstract base model inheriting from `models.Model`:
  ```python
  class TenantAwareModel(models.Model):
      id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
      organization = models.ForeignKey('accounts.Organization', on_delete=models.CASCADE, related_name="%(class)ss")
      created_at = models.DateTimeField(auto_now_add=True)
      updated_at = models.DateTimeField(auto_now=True)
      
      class Meta:
          abstract = True
  ```
- **Tenant Isolation Enforcement**:
  Every query executed by an authenticated user is filtered by `organization = request.user.organization` through custom querysets and DRF permission classes (`IsTenantMember`).

---

## 3. Mandatory Human-In-The-Loop Approval Architecture

To comply with platform safety and YouTube Community Guidelines, TubePilot AI enforces a strict multi-stage video lifecycle:

```
[ IDEA ] -> [ SCRIPT ] -> [ ASSETS (Audio/Image) ] -> [ RENDERING ] -> [ PENDING_APPROVAL ] -> [ SCHEDULED / PUBLISHED ]
                                                                             |
                                                                             |--> [ REJECTED / NEEDS REVISION ]
```

- When a video finishes rendering or metadata is generated, its status is set to `PENDING_APPROVAL`.
- The background publishing task checks:
  ```python
  if video.status != VideoStatus.APPROVED or not video.approved_by:
      raise ApprovalRequiredException("Video cannot be published without explicit human approval.")
  ```
- Every approval action writes an immutable audit record to the `AuditLog` table containing timestamp, user ID, IP address, and asset snapshot.

---

## 4. Hardware Optimization (6 GB VRAM, 16 GB RAM)

1. **Quantization**: Local LLM inferences (via Ollama) use GGUF 4-bit / Q4_K_M quantized weights (`llama3.2:3b` or `qwen2.5:7b`), requiring < 4.5 GB VRAM.
2. **Sequential AI Execution**: Video generation and heavy LLM prompting are serialized through Celery queues with concurrency `concurrency=1` to prevent GPU out-of-memory (OOM) crashes.
3. **External Asset Storage**: Rendered intermediate frames and audio tracks are saved to disk under configured scratch directories, never loaded into memory all at once.

---

## 5. Security Architecture

1. **Zero Secret Storage in Code**: All API keys, database credentials, and secret salts are injected exclusively via environment variables using `django-environ` / `python-dotenv`.
2. **CORS & CSRF**: Granular origin filtering (`http://localhost:3000`).
3. **Least Privilege**: Database user permissions and JWT token expirations are strictly configured.

