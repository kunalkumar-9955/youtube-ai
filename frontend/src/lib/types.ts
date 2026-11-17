export interface SystemHealth {
  status: 'healthy' | 'degraded' | 'offline';
  service: string;
  version: string;
  environment: string;
  timestamp: string;
  latency_ms: number;
  checks: {
    database: {
      status: string;
      engine: string;
      is_postgresql?: boolean;
      error: string | null;
    };
    celery: {
      eager_mode: boolean;
    };
    policies: {
      enforce_human_approval: boolean;
      free_first_mode: boolean;
      multi_tenant_isolation?: string;
    };
  };
  runtime: {
    python: string;
    django: string;
  };
}

export interface SystemOverview {
  status: string;
  summary: {
    total_organizations: number;
    total_channels: number;
    active_channels: number;
    pending_approvals: number;
    scheduled_videos: number;
    human_approval_enforced: boolean;
    ai_provider: string;
  };
  system_limits: {
    max_concurrent_ai_tasks: number;
    hardware_profile: string;
  };
}

export interface YouTubeChannel {
  id: string;
  organization: string;
  organization_name: string;
  channel_id: string;
  title: string;
  handle: string | null;
  description: string;
  custom_url: string | null;
  thumbnail_url: string | null;
  subscriber_count: number;
  video_count: number;
  view_count: number;
  is_active: boolean;
  sync_status: 'CONNECTED' | 'PENDING_AUTH' | 'DISCONNECTED' | 'ERROR';
  human_approval_required: boolean;
  created_at: string;
  updated_at: string;
}

export interface Organization {
  id: string;
  name: string;
  slug: string;
  is_active: boolean;
  member_count: number;
  created_at: string;
  updated_at: string;
}

export interface VideoDraft {
  id: string;
  organization: string;
  organization_name: string;
  channel: string;
  channel_title: string;
  title: string;
  script: string;
  description: string;
  tags: string[];
  status: 'DRAFT' | 'PENDING_APPROVAL' | 'APPROVED' | 'REJECTED' | 'PUBLISHED';
  content_hash: string | null;
  video_file_path?: string | null;
  video_file_hash?: string | null;
  approved_script_version?: number | null;
  approved_by: number | null;
  approver_username?: string;
  approved_at: string | null;
  rejection_reason?: string;
  created_at: string;
  updated_at: string;
}

export interface ResearchSource {
  id: string;
  source_type: string;
  channel_title: string;
  title: string;
  url: string;
  view_count: number;
  relevance_score: number;
  published_at: string | null;
}

export interface ContentIdea {
  id: string;
  title: string;
  format: 'SHORTS' | 'LONG_FORM';
  audience_profile: string;
  content_angle: string;
  hook: string;
  estimated_duration_sec: number;
  rationale: string;
  is_selected: boolean;
  created_at: string;
}

export interface ResearchTopic {
  id: string;
  organization: string;
  organization_name: string;
  title: string;
  category: string;
  relevance_score: number;
  target_language: string;
  status: 'PENDING' | 'IN_PROGRESS' | 'COMPLETED' | 'FAILED';
  sources: ResearchSource[];
  ideas: ContentIdea[];
  created_at: string;
  updated_at: string;
}

export interface AIProviderStatus {
  status: string;
  provider: {
    status: string;
    provider: string;
    latency_ms: number;
    available_models?: string[];
    target_model?: string;
    target_model_ready?: boolean;
    error?: string;
  };
  gpu: {
    available: boolean;
    name?: string;
    vram_total_mb: number;
    vram_used_mb: number;
    gpu_util_percent?: number;
  };
  default_model: string;
  free_policy: {
    cost_per_token: number;
    cloud_apis_used: boolean;
    hardware_allocation: string;
  };
}

export interface SceneItem {
  scene_number: number;
  visual_cue: string;
  audio_narration: string;
  duration_sec: number;
}

export interface ScriptVersion {
  id: string;
  draft: string;
  version_number: number;
  language: 'en' | 'hi';
  format: 'SHORTS' | 'LONG_FORM';
  hook: string;
  storyline: string;
  scene_breakdown: SceneItem[];
  full_script_text: string;
  call_to_action: string;
  created_at: string;
}

export interface VoiceOption {
  id: string;
  name: string;
  gender: string;
}

export interface MediaEngineStatus {
  status: string;
  ffmpeg: {
    available: boolean;
    binary_path: string;
    version: string;
  };
  audio_engine: {
    provider: string;
    languages_supported: string[];
    voices: {
      en: VoiceOption[];
      hi: VoiceOption[];
    };
  };
  image_engine: {
    provider: string;
    themes: string[];
  };
  policies: {
    free_policy: string;
    human_approval_enforced: boolean;
  };
}

export interface MediaAsset {
  id: string;
  organization: string;
  draft: string | null;
  asset_type: 'AUDIO_TRACK' | 'THUMBNAIL' | 'SCENE_SLIDE' | 'FINAL_VIDEO';
  title: string;
  file_path: string;
  file_hash: string;
  duration_sec: number | null;
  file_size_bytes: number;
  resolution: string;
  mime_type: string;
  created_at: string;
}


