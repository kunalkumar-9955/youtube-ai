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
  parent_draft?: string | null;
  latest_script_version_id?: string | null;
  script_format?: 'SHORTS' | 'LONG_FORM' | null;
  estimated_duration_sec?: number | null;
  title: string;
  script: string;
  description: string;
  tags: string[];
  status:
    | 'GENERATING'
    | 'QUALITY_FAILED'
    | 'NEEDS_REVISION'
    | 'DRAFT'
    | 'PENDING_APPROVAL'
    | 'APPROVED'
    | 'RENDERING'
    | 'READY_FOR_PREVIEW'
    | 'REJECTED'
    | 'PUBLISHED';
  quality_score?: number;
  quality_breakdown?: Record<string, number>;
  detected_issues?: string[];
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
  transition?: string;
  visual_generation_prompt?: string;
  sfx_suggestion?: string;
}

export interface ContentPointItem {
  point_number: number;
  heading: string;
  explanation: string;
  claim_type: string;
}

export interface ScriptVersion {
  id: string;
  draft: string;
  draft_title?: string;
  draft_status?: string;
  parent_draft?: string | null;
  version_number: number;
  title?: string;
  language: 'en' | 'hi';
  format: 'SHORTS' | 'LONG_FORM';
  hook: string;
  storyline: string;
  content_points?: ContentPointItem[];
  sources_notes?: {
    sources?: Array<{
      title: string;
      channel_title: string;
      url: string;
      source_type: string;
      retrieval_date?: string | null;
      is_verified_source?: boolean;
      supporting_claims?: string[];
    }>;
    claim_notes?: Array<{
      claim: string;
      classification: string;
      source_note: string;
    }>;
    unverified_warnings?: string[];
    is_verified_research?: boolean;
  };
  scene_breakdown: SceneItem[];
  full_script_text: string;
  call_to_action: string;
  estimated_duration_sec?: number;
  word_count?: number;
  pronunciation_notes?: string[];
  music_mood?: string;
  quality_score?: number;
  quality_breakdown?: Record<string, number>;
  detected_issues?: string[];
  defect_flags?: string[];
  quality_status?: string;
  voice_readiness?: {
    ready?: boolean;
    word_count?: number;
    estimated_duration_sec?: number;
  };
  visual_readiness?: {
    ready?: boolean;
    scenes_count?: number;
    renderer_mode?: string;
    is_motion_video?: boolean;
  };
  provenance?: string;
  generation_metadata?: {
    pipeline_provenance?: string;
    script_provider?: string;
    provider?: string;
    model?: string;
    fallback_used?: boolean;
    fallback_reason?: string | null;
    fallback_reasons?: Record<string, string>;
    agent_providers?: Record<string, string>;
    grounding_mode?: string;
    retrieved_source_urls?: string[];
    retrieved_source_titles?: string[];
    speech_rate_wps?: number | null;
    word_count?: number;
    estimated_duration_sec?: number;
    target_format_requested?: string | null;
  };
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



// ==========================================
// Phase 4: SEO, Analytics & Publishing Types
// ==========================================

export interface TitleSuggestion {
  title: string;
  char_count: number;
  main_keyword: string;
  intent: string;
  rationale: string;
  warnings: string[];
  is_valid_length: boolean;
}

export interface SEOPackage {
  id?: string | null;
  topic: string;
  language: string;
  video_format: string;
  title_suggestions: TitleSuggestion[];
  selected_title: string;
  description: string;
  tags: string[];
  hashtags: string[];
  seo_score: number;
  rating: string;
  score_breakdown: {
    title_score?: { score: number; max: number; reason: string };
    description_score?: { score: number; max: number; reason: string };
    keyword_alignment_score?: { score: number; max: number; reason: string };
    tag_score?: { score: number; max: number; reason: string };
    readability_score?: { score: number; max: number; reason: string };
  };
  suggestions: string[];
  disclaimer: string;
}

export interface CompetitorBenchmark {
  id: string;
  video_id: string;
  video_url: string;
  video_title: string;
  video_description: string;
  competitor_channel_id: string;
  competitor_channel_name: string;
  view_count: number;
  category: string;
  insights: {
    title_length?: number;
    title_word_count?: number;
    has_chapters_in_description?: boolean;
    has_external_links?: boolean;
    tag_count?: number;
    views?: number;
  };
  data_origin: string;
}

export interface SEOStatus {
  status: string;
  supported_languages: string[];
  supported_formats: string[];
  scoring_engine: string;
  youtube_api_status: string;
  free_first_guarantee: boolean;
}

export interface OAuthStatus {
  status: string;
  oauth_configured: boolean;
  reason: string | null;
  supported_scopes: string[];
  token_encryption: string;
  safety_policy: string;
}

export interface ChannelConfig {
  id: string;
  channel: string;
  target_audience: string;
  preferred_language: string;
  content_categories: string[];
  brand_identity: string;
  default_visibility: 'PRIVATE' | 'UNLISTED' | 'PUBLIC';
  default_video_format: 'LONG_FORM' | 'SHORTS';
}

export interface ChannelSnapshot {
  id: string;
  channel: string;
  subscriber_count: number;
  view_count: number;
  video_count: number;
  snapshot_date: string;
  raw_statistics: Record<string, any>;
  created_at: string;
}

export interface AnalyticsSnapshot {
  id: string;
  channel: string;
  date_range: string;
  start_date: string;
  end_date: string;
  total_views: number;
  estimated_minutes_watched: number;
  average_view_duration_seconds: number;
  average_view_percentage: number;
  subscribers_gained: number;
  subscribers_lost: number;
  likes: number;
  comments: number;
  shares: number;
  impressions: number;
  impressions_ctr: number;
  traffic_sources: Record<string, number>;
  geography: Record<string, number>;
  device_types: Record<string, number>;
  source_api: string;
  is_synthetic: boolean;
}

export interface AnalyticsMetric {
  id: string;
  channel: string;
  metric_date: string;
  metric_name: string;
  metric_value: number;
  source_api: string;
}

export interface AnalyticsTrends {
  period: string;
  start_date: string;
  end_date: string;
  metrics: {
    views: { current: number; previous: number; growth_percentage: number; direction: 'UP' | 'DOWN' };
    watch_time_minutes: { current: number; previous: number; growth_percentage: number; direction: 'UP' | 'DOWN' };
    net_subscribers: { current: number; previous: number; growth_percentage: number; direction: 'UP' | 'DOWN' };
    avg_view_duration_seconds: { current: number; previous: number; growth_percentage: number; direction: 'UP' | 'DOWN' };
  };
  traffic_breakdown: Record<string, number>;
  device_breakdown: Record<string, number>;
  geo_breakdown: Record<string, number>;
  data_origin: string;
  is_synthetic: boolean;
}

export interface AnalyticsDashboardData {
  snapshot: AnalyticsSnapshot;
  trends: AnalyticsTrends;
  daily_chart: AnalyticsMetric[];
}

export interface AIAnalyticsInsights {
  channel: string;
  period: string;
  summary: string;
  recommendations: Array<{
    type: string;
    finding: string;
    evidence: string;
    action: string;
  }>;
  suggested_topics: Array<{
    topic: string;
    intent: string;
    rationale: string;
  }>;
  ai_raw_analysis: string;
  disclaimer: string;
}

export interface CalendarItem {
  schedule_id: string;
  draft_id: string;
  title: string;
  channel_title: string;
  scheduled_time_utc: string;
  local_time: string;
  date: string;
  time: string;
  visibility: 'PRIVATE' | 'UNLISTED' | 'PUBLIC';
  status: 'SCHEDULED' | 'IN_PROGRESS' | 'CANCELLED' | 'COMPLETED' | 'FAILED';
  draft_status: string;
  is_approved: boolean;
  user_timezone: string;
}

export interface PublishingApproval {
  id: string;
  draft: string;
  draft_title: string;
  approver: number | null;
  approver_username?: string;
  from_state: string;
  to_state: string;
  video_binary_hash: string;
  metadata_hash: string;
  script_version?: number | null;
  is_public_authorized: boolean;
  emergency_kill_switch_active: boolean;
  notes: string;
  created_at: string;
}

export interface UploadSession {
  id: string;
  draft: string;
  draft_title: string;
  channel: string;
  channel_title: string;
  youtube_video_id: string | null;
  bytes_uploaded: number;
  total_bytes: number;
  visibility: 'PRIVATE' | 'UNLISTED' | 'PUBLIC';
  status: 'INITIALIZED' | 'UPLOADING' | 'COMPLETED' | 'FAILED' | 'CANCELLED';
  retries_attempted: number;
  error_message: string;
  completed_at: string | null;
  thumbnail_uploaded: boolean;
  created_at: string;
}

export interface PublishingStatus {
  status: string;
  human_approval_mandatory: boolean;
  anti_autonomous_upload_policy: string;
  emergency_kill_switch_available: boolean;
  supported_visibilities: string[];
  default_visibility: string;
  resumable_upload_supported: boolean;
  sha256_binary_binding: boolean;
}

// ==========================================
// Phase 5: Community, Audience & Automation
// ==========================================

export interface CommentClassification {
  id: string;
  category: 'POSITIVE' | 'NEGATIVE' | 'NEUTRAL' | 'QUESTION' | 'SUGGESTION' | 'APPRECIATION' | 'COMPLAINT' | 'SPAM' | 'POTENTIALLY_HARMFUL' | 'BUSINESS_INQUIRY';
  confidence: number;
  explanation: string;
  recommended_action: 'REPLY' | 'IGNORE' | 'FLAG_SPAM' | 'INVESTIGATE' | 'ESCALATE';
  is_spam_or_abuse: boolean;
  spam_reasons: string[];
  classified_at: string;
}

export interface ReplyApproval {
  id: string;
  approver: number;
  approver_name: string;
  from_state: string;
  to_state: string;
  reply_text_hash: string;
  notes: string;
  created_at: string;
}

export interface ReplyDraft {
  id: string;
  comment: string;
  reply_text: string;
  tone: 'FRIENDLY' | 'PROFESSIONAL' | 'CONCISE' | 'DETAILED' | 'CLARIFICATION_REQUEST';
  language: 'ENGLISH' | 'HINDI' | 'HINGLISH';
  status: 'PENDING_REVIEW' | 'APPROVED' | 'REJECTED' | 'SCHEDULED' | 'POSTING' | 'POSTED' | 'FAILED' | 'CANCELLED';
  approved_by: number | null;
  approver_name?: string;
  approved_at: string | null;
  scheduled_time_utc: string | null;
  posted_at: string | null;
  posted_reply_id: string;
  error_message: string;
  content_hash: string;
  approval_history: ReplyApproval[];
  created_at: string;
  updated_at: string;
}

export interface CommunityComment {
  id: string;
  channel: string;
  channel_title: string;
  video: string | null;
  youtube_video_id: string;
  comment_id: string;
  parent_comment_id: string;
  author_name: string;
  author_profile_image: string;
  text: string;
  like_count: number;
  published_at: string;
  moderation_status: 'PUBLISHED' | 'HELD_FOR_REVIEW' | 'LIKELY_SPAM';
  is_spam_detected: boolean;
  classification?: CommentClassification | null;
  replies: ReplyDraft[];
  created_at: string;
}

export interface AudienceInsightSnapshot {
  id: string;
  channel: string;
  sample_size: number;
  timeframe_days: number;
  positive_percentage: number;
  negative_percentage: number;
  neutral_percentage: number;
  common_concerns: string[];
  popular_requests: string[];
  audience_interests: string[];
  calculated_at: string;
}

export interface AudienceQuestion {
  id: string;
  channel: string;
  question_text: string;
  frequency: number;
  related_video_title: string;
  suggested_answer: string;
  confidence: number;
  supporting_comment_ids: string[];
  status: 'UNANSWERED' | 'ADDRESSED' | 'TOPIC_CONVERTED';
  created_at: string;
}

export interface ContentDemandSignal {
  id: string;
  channel: string;
  requested_topic: string;
  mention_count: number;
  demand_score: number;
  suggested_format: 'LONG_FORM' | 'SHORTS' | 'SERIES';
  problem_statement: string;
  converted_to_topic: string | null;
  is_converted: boolean;
  created_at: string;
}

export interface AudienceDashboardSummary {
  channel_id: string;
  channel_title: string;
  timeframe_days: number;
  total_comments: number;
  replied_comments: number;
  reply_rate_percentage: number;
  sentiment: {
    sample_size: number;
    timeframe_days: number;
    positive_pct: number;
    negative_pct: number;
    neutral_pct: number;
    common_concerns: string[];
    popular_requests: string[];
    audience_interests: string[];
  };
  top_faqs: {
    id: string;
    question: string;
    frequency: number;
    suggested_answer: string;
    confidence: number;
    status: string;
  }[];
  demand_signals: {
    id: string;
    topic: string;
    mentions: number;
    score: number;
    format: string;
    problem: string;
    is_converted: boolean;
  }[];
}

export interface AutomationExecution {
  id: string;
  execution_id: string;
  workflow: string;
  workflow_name: string;
  status: 'PENDING' | 'RUNNING' | 'SUCCESS' | 'FAILED' | 'CANCELLED';
  started_at: string;
  completed_at: string | null;
  step_logs: {
    step: string;
    status: string;
    details: any;
    timestamp: string;
  }[];
  error_message: string;
  items_processed: number;
  requires_human_attention: boolean;
  human_attention_reason: string;
}

export interface AutomationWorkflow {
  id: string;
  channel: string | null;
  channel_title?: string;
  workflow_type: 'DAILY_COMMUNITY_REVIEW' | 'WEEKLY_CHANNEL_INTELLIGENCE' | 'CONTENT_PRODUCTION_ASSIST' | 'PUBLISHING_READINESS';
  name: string;
  description: string;
  is_enabled: boolean;
  is_paused: boolean;
  schedule_interval_hours: number;
  retry_limit: number;
  execution_lock: boolean;
  last_run_at: string | null;
  next_run_at: string | null;
  config: any;
  latest_execution?: AutomationExecution | null;
  created_at: string;
  updated_at: string;
}

export interface AgentPermission {
  id: string;
  agent_type: string;
  name: string;
  is_enabled: boolean;
  allowed_actions: string[];
  max_daily_invocations: number;
  daily_invocations_count: number;
  requires_human_approval: boolean;
  emergency_stopped: boolean;
  emergency_stop_reason: string;
  created_at: string;
  updated_at: string;
}

export interface AgentExecutionLog {
  id: string;
  agent_type: string;
  action: string;
  authorized: boolean;
  input_summary: string;
  output_summary: string;
  denial_reason: string;
  execution_latency_ms: number;
  created_at: string;
}

export interface UserNotification {
  id: string;
  channel: string | null;
  channel_title?: string;
  category: string;
  priority: 'LOW' | 'NORMAL' | 'HIGH' | 'URGENT';
  title: string;
  message: string;
  action_url: string;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

// Phase 6: Operational Reliability & SaaS System Types
export interface ServiceHealthItem {
  service: string;
  status: 'HEALTHY' | 'DEGRADED' | 'UNAVAILABLE' | 'NOT_CONFIGURED' | 'UNKNOWN';
  latency_ms: number;
  details: Record<string, any>;
  error: string | null;
  last_checked: string;
}

export interface ServiceRegistryReport {
  status: 'HEALTHY' | 'DEGRADED' | 'UNAVAILABLE';
  timestamp: string;
  service_count: number;
  services: ServiceHealthItem[];
}

export interface HardwareMetrics {
  cpu: {
    utilization_percent: number;
    core_count: number;
    physical_cores: number;
  };
  ram: {
    total_gb: number;
    available_gb: number;
    used_percent: number;
    is_low_memory: boolean;
  };
  disk: {
    drive: string;
    total_gb: number;
    free_gb: number;
    used_percent: number;
    is_low_disk: boolean;
  };
  gpu: {
    available: boolean;
    name: string;
    vram_total_mb: number;
    vram_used_mb: number;
    vram_free_mb: number;
    gpu_util_percent: number;
    temperature_c: number;
  };
  target_profile: string;
}

export interface TaskExecution {
  id: string;
  task_id: string;
  organization: string | null;
  organization_name?: string;
  task_type: string;
  status: 'PENDING' | 'QUEUED' | 'RUNNING' | 'RETRYING' | 'COMPLETED' | 'FAILED' | 'CANCELLED' | 'TIMEOUT';
  initiated_by: string | null;
  initiated_by_username?: string;
  started_at: string | null;
  completed_at: string | null;
  retry_count: number;
  max_retries: number;
  progress_percent: number;
  duration_sec: number;
  error_summary: string;
  is_stuck: boolean;
  is_retryable: boolean;
  metadata: Record<string, any>;
  created_at: string;
  updated_at: string;
}

export interface SystemIncident {
  id: string;
  organization: string | null;
  organization_name?: string;
  severity: 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW' | 'INFORMATIONAL';
  category: 'SECURITY' | 'AI_PROVIDER' | 'WORKER_FAILURE' | 'DATABASE' | 'RENDERING' | 'API' | 'STORAGE' | 'SYSTEM';
  title: string;
  description: string;
  status: 'OPEN' | 'ACKNOWLEDGED' | 'RESOLVED';
  component: string;
  resolved_by: string | null;
  resolved_by_username?: string;
  resolved_at: string | null;
  resolution_notes: string;
  created_at: string;
  updated_at: string;
}

// ==========================================
// PHASE 7: AUTONOMOUS INTELLIGENCE TYPES
// ==========================================

export interface ChannelIntelligenceReport {
  id: string;
  organization: string;
  organization_name?: string;
  channel: string;
  channel_title?: string;
  start_date: string;
  end_date: string;
  reporting_period_days: number;
  data_origin: 'LIVE_YOUTUBE_API' | 'SYNTHETIC_HEURISTIC_SIMULATION';
  limitations_disclosure: string;
  total_views: number;
  total_watch_time_hours: number;
  avg_view_duration_seconds: number;
  avg_retention_rate: number;
  subscriber_gain: number;
  format_performance_breakdown: Record<string, any>;
  top_performing_topics: string[];
  underperforming_topics: string[];
  early_drop_off_patterns: Record<string, any>;
  traffic_source_distribution: Record<string, any>;
  overall_recommendations: string[];
  created_at: string;
  updated_at: string;
}

export interface ContentPerformanceAnalysis {
  id: string;
  organization: string;
  organization_name?: string;
  channel: string;
  channel_title?: string;
  video_id: string;
  video_title: string;
  published_at?: string | null;
  total_views: number;
  average_view_duration_seconds: number;
  average_retention_rate: number;
  click_through_rate: number;
  hook_retention_rate: number;
  middle_retention_rate: number;
  end_screen_retention_rate: number;
  primary_drop_off_second: number;
  primary_drop_off_reason: string;
  diagnostic_insights: string[];
  retention_datapoints: Array<{ second: number; retention: number }>;
  created_at: string;
  updated_at: string;
}

export interface TopicOpportunity {
  id: string;
  organization: string;
  channel: string;
  channel_title?: string;
  title: string;
  description: string;
  target_cluster: string;
  format_type: 'SHORT' | 'LONG_FORM' | 'SERIES_EPISODE' | 'LIVESTREAM';
  opportunity_score: number;
  audience_demand_evidence: Record<string, any>;
  competitor_gap_analysis: Record<string, any>;
  priority: 'HIGH' | 'MEDIUM' | 'LOW';
  status: 'DISCOVERED' | 'CONVERTED_TO_DRAFT' | 'DISMISSED';
  converted_draft?: string | null;
  created_at: string;
  updated_at: string;
}

export interface StrategyRecommendation {
  id: string;
  organization: string;
  channel: string;
  channel_title?: string;
  recommendation_type: 'CONTENT_PILLAR_SHIFT' | 'MULTI_PART_SERIES' | 'FORMAT_EXPERIMENT' | 'PACING_ADJUSTMENT' | 'CALL_TO_ACTION_OPTIMIZATION';
  title: string;
  rationale: string;
  supporting_data_points: Record<string, any>;
  expected_impact: string;
  effort_level: 'LOW' | 'MEDIUM' | 'HIGH';
  series_plan: string[];
  status: 'PROPOSED' | 'ACCEPTED' | 'REJECTED' | 'IMPLEMENTED';
  created_at: string;
  updated_at: string;
}

export interface ExperimentVariant {
  id: string;
  variant_label: string;
  variant_text: string;
  image_path?: string | null;
  impressions: number;
  clicks: number;
  measured_ctr: number;
  is_winner: boolean;
  statistical_confidence: number;
}

export interface OptimizationExperiment {
  id: string;
  organization: string;
  channel: string;
  channel_title?: string;
  experiment_type: 'TITLE' | 'THUMBNAIL' | 'PUBLISHING_TIME';
  target_video_title: string;
  status: 'DRAFT' | 'ACTIVE' | 'CONCLUDED' | 'CANCELLED';
  variants: ExperimentVariant[];
  winning_variant?: ExperimentVariant | null;
  analysis_summary: string;
  created_at: string;
  updated_at: string;
}

export interface RecommendationOutcome {
  id: string;
  organization: string;
  channel: string;
  channel_title?: string;
  recommendation_id: string;
  recommendation_type: string;
  recommendation_payload: Record<string, any>;
  supporting_evidence: Record<string, any>;
  confidence_score: number;
  user_decision: 'ACCEPTED' | 'REJECTED' | 'MODIFIED' | 'PENDING';
  user_feedback_notes: string;
  implemented_draft?: string | null;
  baseline_metrics: Record<string, any>;
  post_implementation_metrics: Record<string, any>;
  measured_outcome: 'IMPROVED' | 'NO_SIGNIFICANT_CHANGE' | 'DECLINED' | 'INCONCLUSIVE' | 'NOT_IMPLEMENTED';
  measured_lift_percent: number;
  outcome_notes: string;
  evaluated_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface LearningAdjustment {
  id: string;
  organization: string;
  channel: string;
  channel_title?: string;
  feature_name: string;
  original_weight: number;
  adjusted_weight: number;
  sample_size: number;
  reason: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface PublishingTimeAnalysisData {
  channel_id: string;
  channel_title: string;
  data_origin: string;
  sample_size: number;
  recommended_windows: Array<{
    day: string;
    day_index: number;
    hour: number;
    formatted_window: string;
    expected_viewer_activity_score: number;
    recommended_reason: string;
  }>;
  hourly_heatmap: Record<string, number>;
  confidence_score: number;
  correlation_disclaimer: string;
}

export interface MultiChannelComparisonData {
  organization_id: string;
  organization_name: string;
  total_channels_analyzed: number;
  benchmark_average_views: number;
  benchmark_average_retention: number;
  channels: Array<{
    channel_id: string;
    channel_title: string;
    subscriber_count: number;
    total_views: number;
    average_retention_rate: number;
    normalized_views_per_subscriber: number;
    status: string;
    top_strength: string;
    improvement_priority: string;
  }>;
  portfolio_recommendations: string[];
}

