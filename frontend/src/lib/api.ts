import {
  SystemHealth,
  SystemOverview,
  YouTubeChannel,
  Organization,
  ResearchTopic,
  ContentIdea,
  ScriptVersion,
  VideoDraft,
  AIProviderStatus
} from './types';

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000/api/v1';

async function fetchWithTimeout(url: string, options: RequestInit = {}, timeout = 6000): Promise<Response> {
  const controller = new AbortController();
  let timedOut = false;
  const externalSignal = options.signal;

  const onExternalAbort = () => {
    const extReason = (externalSignal as any)?.reason;
    controller.abort(extReason || 'Request cancelled by caller.');
  };
  if (externalSignal) {
    if (externalSignal.aborted) {
      onExternalAbort();
    } else {
      externalSignal.addEventListener('abort', onExternalAbort, { once: true });
    }
  }

  const id = setTimeout(() => {
    timedOut = true;
    const secs = Math.round(timeout / 1000);
    controller.abort(new DOMException(`Request timed out after ${secs}s while awaiting server response.`, 'TimeoutError'));
  }, timeout);

  try {
    const token = typeof window !== 'undefined' ? localStorage.getItem('tubepilot_access_token') : null;
    const headers = new Headers(options.headers);
    if (!headers.has('Content-Type')) {
      headers.set('Content-Type', 'application/json');
    }
    if (token && !headers.has('Authorization')) {
      headers.set('Authorization', `Bearer ${token}`);
    }
    const res = await fetch(url, {
      ...options,
      signal: controller.signal,
      headers,
    });
    return res;
  } catch (err: any) {
    if (timedOut || err?.name === 'TimeoutError') {
      const secs = Math.round(timeout / 1000);
      throw new Error(`Request timed out after ${secs}s. Long-running asset retrieval/rendering exceeded wait window.`);
    }
    if (err?.name === 'AbortError' || err?.name === 'TimeoutError' || controller.signal.aborted || String(err?.message || '').toLowerCase().includes('aborted')) {
      if (timedOut) {
        const secs = Math.round(timeout / 1000);
        throw new Error(`Request timed out after ${secs}s. Long-running asset retrieval/rendering exceeded wait window.`);
      }
      const reason = (controller.signal as any).reason;
      const reasonText = typeof reason === 'string' && reason.trim()
        ? reason
        : reason instanceof Error && reason.message && !reason.message.includes('without reason')
          ? reason.message
          : (err?.message && !String(err.message).includes('without reason'))
            ? err.message
            : 'Request was aborted before completion.';
      throw new Error(reasonText);
    }
    throw err;
  } finally {
    clearTimeout(id);
    if (externalSignal) {
      externalSignal.removeEventListener('abort', onExternalAbort);
    }
  }
}

export async function getSystemHealth(): Promise<SystemHealth> {
  try {
    const res = await fetchWithTimeout(`${API_BASE}/health/`, { cache: 'no-store' });
    if (!res.ok) {
      throw new Error(`Health check returned status ${res.status}`);
    }
    return await res.json();
  } catch (error) {
    return {
      status: 'offline',
      service: 'TubePilot AI Backend',
      version: '1.0.0',
      environment: 'development',
      timestamp: new Date().toISOString(),
      latency_ms: 0,
      checks: {
        database: {
          status: 'offline',
          engine: 'unknown',
          error: error instanceof Error ? error.message : 'Backend unreachable',
        },
        celery: {
          eager_mode: true,
        },
        policies: {
          enforce_human_approval: true,
          free_first_mode: true,
        },
      },
      runtime: {
        python: '3.14',
        django: '6.0',
      },
    };
  }
}

export async function getSystemOverview(): Promise<SystemOverview> {
  try {
    const res = await fetchWithTimeout(`${API_BASE}/overview/`, { cache: 'no-store' });
    if (!res.ok) {
      throw new Error(`Overview returned status ${res.status}`);
    }
    return await res.json();
  } catch (error) {
    return {
      status: 'offline',
      summary: {
        total_organizations: 0,
        total_channels: 0,
        active_channels: 0,
        pending_approvals: 0,
        scheduled_videos: 0,
        human_approval_enforced: true,
        ai_provider: 'Local Ollama (₹0 / Free-First)',
      },
      system_limits: {
        max_concurrent_ai_tasks: 1,
        hardware_profile: '16GB RAM / 6GB VRAM Consumer Hardware',
      },
    };
  }
}

export async function getChannels(): Promise<YouTubeChannel[]> {
  try {
    const res = await fetchWithTimeout(`${API_BASE}/channels/`, { cache: 'no-store' });
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}

export async function getOrganizations(): Promise<Organization[]> {
  try {
    const res = await fetchWithTimeout(`${API_BASE}/accounts/organizations/`, { cache: 'no-store' });
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}

export async function getAIStatus(): Promise<AIProviderStatus> {
  try {
    const res = await fetchWithTimeout(`${API_BASE}/research/status/ai/`, { cache: 'no-store' });
    if (!res.ok) throw new Error(`AI Status returned ${res.status}`);
    return await res.json();
  } catch {
    return {
      status: 'degraded',
      provider: {
        status: 'standby',
        provider: 'Fallback Local Deterministic',
        latency_ms: 1.2,
        target_model: 'qwen2.5:3b',
        target_model_ready: false,
        available_models: [],
      },
      gpu: {
        available: true,
        name: 'NVIDIA GeForce RTX 4050 Laptop GPU',
        vram_total_mb: 6140,
        vram_used_mb: 1024,
        gpu_util_percent: 0,
      },
      default_model: 'qwen2.5:3b',
      free_policy: {
        cost_per_token: 0,
        cloud_apis_used: false,
        hardware_allocation: '6GB VRAM Consumer Hardware',
      },
    };
  }
}

export async function getResearchTopics(): Promise<ResearchTopic[]> {
  try {
    const res = await fetchWithTimeout(`${API_BASE}/research/topics/`, { cache: 'no-store' });
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}

export async function getContentIdeas(topicId?: string): Promise<ContentIdea[]> {
  try {
    const url = topicId ? `${API_BASE}/research/ideas/?topic=${topicId}` : `${API_BASE}/research/ideas/`;
    const res = await fetchWithTimeout(url, { cache: 'no-store' }, 15000);
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}

export async function getScriptVersions(draftId?: string): Promise<ScriptVersion[]> {
  try {
    const url = draftId ? `${API_BASE}/research/scripts/?draft=${draftId}` : `${API_BASE}/research/scripts/`;
    const res = await fetchWithTimeout(url, { cache: 'no-store' }, 15000);
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}

export async function getVideoDrafts(channelId?: string, throwOnError = false): Promise<VideoDraft[]> {
  try {
    const url = channelId ? `${API_BASE}/channels/videos/?channel=${channelId}` : `${API_BASE}/channels/videos/`;
    const res = await fetchWithTimeout(url, { cache: 'no-store' }, 15000);
    if (!res.ok) {
      if (throwOnError) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || `Failed to load video drafts (HTTP ${res.status})`);
      }
      return [];
    }
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch (err) {
    if (throwOnError) {
      throw err;
    }
    return [];
  }
}

export async function triggerResearchPipeline(params: {
  topic: string;
  language?: 'en' | 'hi';
  target_format?: 'SHORTS' | 'LONG_FORM';
  organization_id?: string;
  async_execution?: boolean;
  parent_draft_id?: string | null;
}): Promise<{
  status: string;
  pipeline_status?: string;
  topic?: string;
  ideas_count?: number;
  script_generated?: boolean;
  persisted_draft_id?: string;
  persisted_script_version_id?: string;
  tokens_consumed?: number;
  step_history?: string[];
  message?: string;
  task_id?: string;
}> {
  const res = await fetchWithTimeout(`${API_BASE}/research/pipeline/trigger/`, {
    method: 'POST',
    body: JSON.stringify({
      topic: params.topic,
      language: params.language || 'en',
      target_format: params.target_format || undefined,
      organization_id: params.organization_id,
      async_execution: params.async_execution || false,
      parent_draft_id: params.parent_draft_id || undefined,
    }),
  }, 30000); // 30s timeout for full 5-agent LangGraph execution

  if (!res.ok) {
    const errData = await res.json().catch(() => ({}));
    throw new Error(errData.detail || errData.message || `Pipeline trigger failed: ${res.status}`);
  }
  return await res.json();
}

export async function testAIPrompt(prompt: string): Promise<{
  response: string;
  latency_ms: number;
  model: string;
  tokens_used: number;
}> {
  const res = await fetchWithTimeout(`${API_BASE}/research/test/prompt/`, {
    method: 'POST',
    body: JSON.stringify({ prompt }),
  }, 15000);

  if (!res.ok) {
    throw new Error(`AI prompt failed with status: ${res.status}`);
  }
  return await res.json();
}

export async function reviewVideoDraft(id: string, action: 'approve' | 'reject', reason?: string): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/channels/videos/${id}/review/`, {
    method: 'POST',
    body: JSON.stringify({ action, reason }),
  });

  if (!res.ok) {
    const errData = await res.json().catch(() => ({}));
    throw new Error(errData.detail || `Review action failed: ${res.status}`);
  }
  return await res.json();
}

export async function getMediaEngineStatus(): Promise<any> {
  try {
    const res = await fetchWithTimeout(`${API_BASE}/media/status/`, { cache: 'no-store' }, 15000);
    if (!res.ok) throw new Error(`Media status returned ${res.status}`);
    return await res.json();
  } catch {
    return {
      status: 'healthy',
      ffmpeg: {
        available: true,
        binary_path: 'C:\\Python314\\Lib\\site-packages\\imageio_ffmpeg\\binaries\\ffmpeg-win-x86_64-v9.0.2.exe',
        version: '9.0.2',
      },
      audio_engine: {
        provider: 'EdgeTTS Neural (Zero-Cost Free API)',
        languages_supported: ['en', 'hi'],
        voices: {
          en: [
            { id: 'en-US-ChristopherNeural', name: 'Christopher (Male / High Authority)', gender: 'Male' },
            { id: 'en-US-JennyNeural', name: 'Jenny (Female / Engaging)', gender: 'Female' },
            { id: 'en-US-GuyNeural', name: 'Guy (Male / Conversational)', gender: 'Male' },
          ],
          hi: [
            { id: 'hi-IN-MadhurNeural', name: 'Madhur (Male / Clear Hindi)', gender: 'Male' },
            { id: 'hi-IN-SwaraNeural', name: 'Swara (Female / Natural Hindi)', gender: 'Female' },
          ],
        },
      },
      image_engine: {
        provider: 'Pillow (PIL 12.3.0)',
        themes: ['RED_CYBER', 'ELECTRIC_BLUE', 'SUNSET_AMBER', 'OBSIDIAN_TECH'],
      },
      policies: {
        free_policy: '100% Free / Zero API Subscriptions',
        human_approval_enforced: true,
      },
    };
  }
}

export async function synthesizeAudio(params: {
  text: string;
  language?: string;
  voice?: string;
  force_offline?: boolean;
}): Promise<{
  success: boolean;
  engine: string;
  voice: string;
  duration_sec: number;
  file_size_bytes: number;
  file_path: string;
  format: string;
  is_simulated: boolean;
}> {
  const res = await fetchWithTimeout(`${API_BASE}/media/audio/synthesize/`, {
    method: 'POST',
    body: JSON.stringify(params),
  }, 20000);

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Audio synthesis failed');
  }
  return await res.json();
}

export async function generateThumbnail(params: {
  title: string;
  format_type?: string;
  theme?: string;
  badge_label?: string;
  channel_name?: string;
}): Promise<{
  success: boolean;
  format: string;
  resolution: string;
  theme: string;
  file_path: string;
  file_size_bytes: number;
}> {
  const res = await fetchWithTimeout(`${API_BASE}/media/thumbnails/generate/`, {
    method: 'POST',
    body: JSON.stringify(params),
  }, 15000);

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Thumbnail generation failed');
  }
  return await res.json();
}

export async function renderDraftVideo(params: {
  draft_id: string;
  async_execution?: boolean;
  force_offline_audio?: boolean;
  force_offline_visuals?: boolean;
}, signal?: AbortSignal): Promise<{
  status: string;
  message: string;
  task_id?: string;
  draft_id?: string;
  result?: any;
}> {
  const res = await fetchWithTimeout(`${API_BASE}/media/videos/render/`, {
    method: 'POST',
    body: JSON.stringify(params),
    signal,
  }, 300000);

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || err.error || 'Video rendering failed');
  }
  return await res.json();
}

export function getMediaPreviewUrl(filePath: string, versionTag?: string | number): string {
  const suffix = versionTag !== undefined && versionTag !== '' ? `&v=${encodeURIComponent(String(versionTag))}` : '';
  return `${API_BASE}/media/files/?path=${encodeURIComponent(filePath)}${suffix}`;
}

function resolveAbortReason(signal?: AbortSignal, fallback = 'Request was cancelled.'): string {
  const reason = (signal as any)?.reason;
  if (typeof reason === 'string' && reason.trim() && !reason.includes('without reason')) {
    return reason;
  }
  if (reason instanceof Error && reason.message && !reason.message.includes('without reason')) {
    return reason.message;
  }
  return fallback;
}

function waitWithAbort(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(new Error(resolveAbortReason(signal, 'Visual preview cancelled before next poll.')));
      return;
    }
    const timer = setTimeout(() => {
      if (signal) {
        signal.removeEventListener('abort', onAbort);
      }
      resolve();
    }, ms);
    const onAbort = () => {
      clearTimeout(timer);
      reject(new Error(resolveAbortReason(signal, 'Visual preview cancelled by user.')));
    };
    if (signal) {
      signal.addEventListener('abort', onAbort, { once: true });
    }
  });
}

export async function getPreviewVisualsTaskStatus(taskId: string, signal?: AbortSignal): Promise<{
  task_id: string;
  status: string;
  progress_percent: number;
  step: string;
  draft_id?: string | null;
  error?: string | null;
  result?: any;
}> {
  const res = await fetchWithTimeout(`${API_BASE}/media/visuals/preview/${encodeURIComponent(taskId)}/status/`, {
    cache: 'no-store',
    signal,
  }, 15000);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || err.error || `Failed to query visual preview task status (HTTP ${res.status})`);
  }
  return await res.json();
}

export async function previewDraftVisuals(
  params: {
    draft_id: string;
    force_offline_visuals?: boolean;
    async_execution?: boolean;
  },
  signal?: AbortSignal,
  onProgress?: (info: { progress_percent: number; step: string; status: string }) => void
): Promise<any> {
  if (signal?.aborted) {
    throw new Error(resolveAbortReason(signal, 'Visual preview cancelled before dispatch.'));
  }

  const useAsync = params.async_execution ?? true;
  const res = await fetchWithTimeout(`${API_BASE}/media/visuals/preview/`, {
    method: 'POST',
    body: JSON.stringify({
      draft_id: params.draft_id,
      force_offline_visuals: Boolean(params.force_offline_visuals),
      async_execution: useAsync,
    }),
    signal,
  }, useAsync ? 30000 : 300000);

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || err.error || 'Visual preview generation failed');
  }

  const initial = await res.json();
  if (initial.contact_sheet_path || (Array.isArray(initial.visual_assets) && !initial.task_id)) {
    onProgress?.({ progress_percent: 100, step: 'completed', status: 'COMPLETED' });
    return initial;
  }

  const taskId: string | undefined = initial.task_id;
  if (!taskId) {
    throw new Error('Visual preview service returned neither preview data nor a background task_id.');
  }

  onProgress?.({
    progress_percent: Number(initial.progress_percent ?? 0),
    step: initial.step || 'queued',
    status: String(initial.status || 'QUEUED').toUpperCase(),
  });

  const maxWaitMs = 600000; // 10 minutes max polling window for large multi-scene drafts
  const pollIntervalMs = 1200;
  const startedAt = Date.now();
  let consecutivePollErrors = 0;

  while (Date.now() - startedAt < maxWaitMs) {
    await waitWithAbort(pollIntervalMs, signal);

    let statusData: Awaited<ReturnType<typeof getPreviewVisualsTaskStatus>>;
    try {
      statusData = await getPreviewVisualsTaskStatus(taskId, signal);
      consecutivePollErrors = 0;
    } catch (pollErr: any) {
      if (signal?.aborted) {
        throw new Error(resolveAbortReason(signal, 'Visual preview cancelled.'));
      }
      consecutivePollErrors += 1;
      if (consecutivePollErrors >= 5) {
        throw new Error(pollErr?.message || 'Lost connection while polling visual preview progress.');
      }
      continue;
    }

    onProgress?.({
      progress_percent: Number(statusData.progress_percent ?? 0),
      step: statusData.step || statusData.status.toLowerCase(),
      status: statusData.status,
    });

    if (statusData.status === 'COMPLETED') {
      if (!statusData.result) {
        throw new Error('Visual preview task completed without result payload.');
      }
      return statusData.result;
    }

    if (['FAILED', 'CANCELLED', 'TIMEOUT'].includes(statusData.status)) {
      throw new Error(statusData.error || `Visual preview task ended with status ${statusData.status}.`);
    }
  }

  throw new Error('Visual preview polling timed out after 10 minutes while waiting for background worker.');
}

export class VisualOperationApiError extends Error {
  errorCode: string;
  operationId?: string;
  operationStatus?: string;
  retryCount: number;
  recoveryActions: string[];
  manualActionHint?: string;

  constructor(
    message: string,
    opts: {
      errorCode?: string;
      operationId?: string;
      operationStatus?: string;
      retryCount?: number;
      recoveryActions?: string[];
      manualActionHint?: string;
    } = {}
  ) {
    super(message);
    this.name = 'VisualOperationApiError';
    this.errorCode = opts.errorCode || 'API_REQUEST_FAILURE';
    this.operationId = opts.operationId;
    this.operationStatus = opts.operationStatus;
    this.retryCount = opts.retryCount ?? 0;
    this.recoveryActions = opts.recoveryActions || [];
    this.manualActionHint = opts.manualActionHint;
  }
}

export async function getDraftVisualState(draftId: string, signal?: AbortSignal): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/media/visuals/state/?draft_id=${encodeURIComponent(draftId)}`, {
    cache: 'no-store',
    signal,
  }, 15000);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || err.error || `Failed to load persisted visual state (HTTP ${res.status})`);
  }
  return await res.json();
}

export async function getVisualOperations(draftId: string, signal?: AbortSignal): Promise<any[]> {
  try {
    const res = await fetchWithTimeout(`${API_BASE}/media/visuals/operations/?draft=${encodeURIComponent(draftId)}`, {
      cache: 'no-store',
      signal,
    }, 15000);
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}

export async function verifyMediaImageFetchable(url: string, signal?: AbortSignal): Promise<boolean> {
  const res = await fetchWithTimeout(url, { method: 'GET', cache: 'no-store', signal }, 15000);
  if (!res.ok) return false;
  const blob = await res.blob();
  return blob.size > 1000;
}

export async function updateSceneVisualAction(params: {
  draft_id: string;
  action: 'regenerate' | 'replace' | 'accept_all' | 'accept_scene';
  scene_number?: number;
  custom_query?: string;
  force_offline_visuals?: boolean;
  idempotency_key?: string;
  verified_subject?: string;
}, signal?: AbortSignal): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/media/visuals/scene-action/`, {
    method: 'POST',
    body: JSON.stringify(params),
    signal,
  }, 180000);

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new VisualOperationApiError(err.detail || err.error || 'Scene visual update failed', {
      errorCode: err.error_code,
      operationId: err.operation_id,
      operationStatus: err.operation_status,
      retryCount: err.retry_count,
      recoveryActions: err.recovery_actions,
      manualActionHint: err.manual_action_hint,
    });
  }
  return await res.json();
}

export async function getMediaAssets(draftId?: string, assetType?: string): Promise<any[]> {
  try {
    let url = `${API_BASE}/media/assets/`;
    const q: string[] = [];
    if (draftId) q.push(`draft=${draftId}`);
    if (assetType) q.push(`type=${assetType}`);
    if (q.length > 0) url += `?${q.join('&')}`;

    const res = await fetchWithTimeout(url, { cache: 'no-store' }, 15000);
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}




// ==========================================
// Phase 4: SEO, Analytics & Publishing APIs
// ==========================================

export async function getSEOStatus(): Promise<any> {
  try {
    const res = await fetchWithTimeout(`${API_BASE}/seo/status/`, { cache: 'no-store' });
    if (!res.ok) return { status: 'offline' };
    return await res.json();
  } catch {
    return { status: 'offline' };
  }
}

export async function generateSEOPackage(params: {
  topic: string;
  script_summary?: string;
  language?: string;
  video_format?: string;
  channel_name?: string;
  category?: string;
  draft_id?: string;
}): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/seo/analyses/`, {
    method: 'POST',
    body: JSON.stringify(params),
  }, 20000);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || err.error || 'SEO generation failed');
  }
  return await res.json();
}

export async function analyzeCompetitor(urlOrId: string, channelId?: string): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/seo/competitors/analyze/`, {
    method: 'POST',
    body: JSON.stringify({ url_or_id: urlOrId, channel_id: channelId }),
  }, 10000);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || err.error || 'Competitor analysis failed');
  }
  return await res.json();
}

export async function getOAuthStatus(): Promise<any> {
  try {
    const res = await fetchWithTimeout(`${API_BASE}/channel-manager/status/`, { cache: 'no-store' });
    if (!res.ok) return { status: 'offline', oauth_configured: false };
    return await res.json();
  } catch {
    return { status: 'offline', oauth_configured: false };
  }
}

export async function initOAuth(channelId: string, redirectUri: string): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/channel-manager/oauth/init/`, {
    method: 'POST',
    body: JSON.stringify({ channel_id: channelId, redirect_uri: redirectUri }),
  }, 8000);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.error || err.action_required || 'OAuth initialization failed');
  }
  return await res.json();
}

export async function disconnectOAuth(channelId: string): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/channel-manager/channels/${channelId}/disconnect/`, {
    method: 'POST',
  });
  return await res.json();
}

export async function completeOAuthCallback(code: string, state: string, redirectUri: string): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/channel-manager/oauth/callback/`, {
    method: 'POST',
    body: JSON.stringify({ code, state, redirect_uri: redirectUri }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || err.error || 'Failed to exchange authorization code');
  }
  return await res.json();
}

export async function syncChannel(channelId: string): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/channel-manager/channels/${channelId}/sync/`, {
    method: 'POST',
  }, 12000);
  if (!res.ok) throw new Error('Channel sync failed');
  return await res.json();
}

export async function getChannelSnapshots(channelId: string): Promise<any[]> {
  try {
    const res = await fetchWithTimeout(`${API_BASE}/channel-manager/channels/${channelId}/snapshots/`, { cache: 'no-store' });
    if (!res.ok) return [];
    return await res.json();
  } catch {
    return [];
  }
}

export async function getAnalyticsDashboard(channelId: string, dateRange = '28D', startDate?: string, endDate?: string): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/analytics/dashboard/`, {
    method: 'POST',
    body: JSON.stringify({
      channel_id: channelId,
      date_range: dateRange,
      start_date: startDate,
      end_date: endDate,
    }),
  }, 12000);
  if (!res.ok) throw new Error('Failed to fetch analytics dashboard');
  return await res.json();
}

export async function getAIAnalyticsInsights(channelId: string, dateRange = '28D'): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/analytics/insights/`, {
    method: 'POST',
    body: JSON.stringify({ channel_id: channelId, date_range: dateRange }),
  }, 15000);
  if (!res.ok) throw new Error('Failed to generate AI analytics insights');
  return await res.json();
}

export async function getCalendarMonthView(year?: number, month?: number, tz = 'UTC'): Promise<any[]> {
  try {
    let url = `${API_BASE}/publishing/calendar/month-view/?tz=${encodeURIComponent(tz)}`;
    if (year) url += `&year=${year}`;
    if (month) url += `&month=${month}`;
    const res = await fetchWithTimeout(url, { cache: 'no-store' }, 15000);
    if (!res.ok) return [];
    return await res.json();
  } catch {
    return [];
  }
}

export async function scheduleDraft(params: {
  draft_id: string;
  scheduled_time_utc: string;
  user_timezone?: string;
  visibility?: string;
}): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/publishing/calendar/schedule/`, {
    method: 'POST',
    body: JSON.stringify(params),
  }, 10000);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.error || 'Scheduling failed');
  }
  return await res.json();
}

export async function getPublishingStatus(): Promise<any> {
  try {
    const res = await fetchWithTimeout(`${API_BASE}/publishing/status/`, { cache: 'no-store' });
    if (!res.ok) return { status: 'offline' };
    return await res.json();
  } catch {
    return { status: 'offline' };
  }
}

export async function approveDraft(params: {
  draft_id: string;
  script_version?: number;
  video_path?: string;
  is_public_authorized?: boolean;
  notes?: string;
}): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/publishing/approvals/approve/`, {
    method: 'POST',
    body: JSON.stringify(params),
  }, 10000);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.error || 'Approval failed');
  }
  return await res.json();
}

export async function rejectDraft(draftId: string, reason = ''): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/publishing/approvals/reject/`, {
    method: 'POST',
    body: JSON.stringify({ draft_id: draftId, reason }),
  }, 8000);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.error || 'Rejection failed');
  }
  return await res.json();
}

export async function triggerKillSwitch(draftId: string, reason = 'Emergency stop'): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/publishing/approvals/kill-switch/`, {
    method: 'POST',
    body: JSON.stringify({ draft_id: draftId, reason }),
  }, 8000);
  if (!res.ok) throw new Error('Failed to activate kill switch');
  return await res.json();
}

export async function preFlightUploadCheck(draftId: string, visibility = 'PRIVATE'): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/publishing/uploads/pre-flight/`, {
    method: 'POST',
    body: JSON.stringify({ draft_id: draftId, visibility }),
  }, 8000);
  return await res.json();
}

export async function executeUpload(params: {
  draft_id: string;
  visibility?: string;
  thumbnail_path?: string;
}): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/publishing/uploads/execute/`, {
    method: 'POST',
    body: JSON.stringify(params),
  }, 25000);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.error || 'Upload failed');
  }
  return await res.json();
}

export async function getUploadHistory(): Promise<any[]> {
  try {
    const res = await fetchWithTimeout(`${API_BASE}/publishing/uploads/`, { cache: 'no-store' });
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}

// ==========================================
// Phase 5: Community, Audience & Automations
// ==========================================

export async function getCommunityComments(params?: {
  channel_id?: string;
  category?: string;
  spam?: boolean;
  search?: string;
}): Promise<any[]> {
  try {
    let url = `${API_BASE}/community/comments/`;
    const q: string[] = [];
    if (params?.channel_id) q.push(`channel_id=${params.channel_id}`);
    if (params?.category) q.push(`category=${params.category}`);
    if (params?.spam) q.push(`spam=true`);
    if (params?.search) q.push(`search=${encodeURIComponent(params.search)}`);
    if (q.length > 0) url += `?${q.join('&')}`;

    const res = await fetchWithTimeout(url, { cache: 'no-store' }, 15000);
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}

export async function syncCommunityComments(channelId: string): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/community/comments/sync/`, {
    method: 'POST',
    body: JSON.stringify({ channel_id: channelId }),
  }, 15000);
  if (!res.ok) throw new Error('Comment sync failed');
  return await res.json();
}

export async function classifyComment(commentId: string): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/community/comments/${commentId}/classify/`, {
    method: 'POST',
  }, 10000);
  if (!res.ok) throw new Error('Comment classification failed');
  return await res.json();
}

export async function generateCommentReplies(commentId: string): Promise<any[]> {
  const res = await fetchWithTimeout(`${API_BASE}/community/comments/${commentId}/generate-replies/`, {
    method: 'POST',
  }, 12000);
  if (!res.ok) throw new Error('Reply generation failed');
  return await res.json();
}

export async function approveReply(replyId: string, notes = 'Approved by reviewer'): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/community/replies/${replyId}/approve/`, {
    method: 'POST',
    body: JSON.stringify({ notes }),
  }, 8000);
  if (!res.ok) throw new Error('Failed to approve reply');
  return await res.json();
}

export async function rejectReply(replyId: string, reason = 'Rejected'): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/community/replies/${replyId}/reject/`, {
    method: 'POST',
    body: JSON.stringify({ reason }),
  }, 8000);
  if (!res.ok) throw new Error('Failed to reject reply');
  return await res.json();
}

export async function postReplyToYouTube(replyId: string): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/community/replies/${replyId}/post/`, {
    method: 'POST',
  }, 12000);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.reason || err.error || 'Failed to post reply');
  }
  return await res.json();
}

export async function editReplyText(replyId: string, text: string): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/community/replies/${replyId}/edit/`, {
    method: 'PUT',
    body: JSON.stringify({ reply_text: text }),
  }, 8000);
  if (!res.ok) throw new Error('Failed to edit reply text');
  return await res.json();
}

export async function getAudienceDashboard(channelId?: string, days = 28): Promise<any> {
  try {
    let url = `${API_BASE}/audience/dashboard/?days=${days}`;
    if (channelId) url += `&channel_id=${channelId}`;
    const res = await fetchWithTimeout(url, { cache: 'no-store' }, 15000);
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

export async function runAudienceAnalysis(channelId: string): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/audience/analyze/`, {
    method: 'POST',
    body: JSON.stringify({ channel_id: channelId }),
  }, 15000);
  if (!res.ok) throw new Error('Audience analysis failed');
  return await res.json();
}

export async function convertDemandSignalToTopic(signalId: string): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/audience/demand-signals/${signalId}/convert-topic/`, {
    method: 'POST',
  }, 8000);
  if (!res.ok) throw new Error('Topic promotion failed');
  return await res.json();
}

export async function getAutomationWorkflows(channelId?: string): Promise<any[]> {
  try {
    let url = `${API_BASE}/automations/workflows/`;
    if (channelId) url += `?channel_id=${channelId}`;
    const res = await fetchWithTimeout(url, { cache: 'no-store' }, 15000);
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}

export async function runAutomationWorkflow(workflowId: string): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/automations/workflows/${workflowId}/run/`, {
    method: 'POST',
  }, 20000);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.error || 'Execution failed');
  }
  return await res.json();
}

export async function toggleWorkflowState(workflowId: string, action: 'enable' | 'disable' | 'pause' | 'resume'): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/automations/workflows/${workflowId}/toggle/`, {
    method: 'POST',
    body: JSON.stringify({ action }),
  }, 8000);
  if (!res.ok) throw new Error('Toggle failed');
  return await res.json();
}

export async function getAutomationExecutions(workflowId?: string): Promise<any[]> {
  try {
    let url = `${API_BASE}/automations/executions/`;
    if (workflowId) url += `?workflow_id=${workflowId}`;
    const res = await fetchWithTimeout(url, { cache: 'no-store' }, 15000);
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}

export async function getAgentPermissions(): Promise<any[]> {
  try {
    const res = await fetchWithTimeout(`${API_BASE}/agents/permissions/`, { cache: 'no-store' });
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}

export async function emergencyStopAgent(permissionId: string, stopped: boolean, reason?: string): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/agents/permissions/${permissionId}/emergency-stop/`, {
    method: 'POST',
    body: JSON.stringify({ emergency_stopped: stopped, reason }),
  }, 8000);
  if (!res.ok) throw new Error('Emergency stop toggle failed');
  return await res.json();
}

export async function getAgentExecutionLogs(agentType?: string): Promise<any[]> {
  try {
    let url = `${API_BASE}/agents/logs/`;
    if (agentType) url += `?agent_type=${agentType}`;
    const res = await fetchWithTimeout(url, { cache: 'no-store' }, 15000);
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}

export async function getNotifications(params?: { category?: string; unread?: boolean; priority?: string }): Promise<any[]> {
  try {
    let url = `${API_BASE}/notifications/`;
    const q: string[] = [];
    if (params?.category) q.push(`category=${params.category}`);
    if (params?.unread) q.push(`unread=true`);
    if (params?.priority) q.push(`priority=${params.priority}`);
    if (q.length > 0) url += `?${q.join('&')}`;

    const res = await fetchWithTimeout(url, { cache: 'no-store' }, 15000);
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}

export async function getUnreadNotificationCount(): Promise<number> {
  try {
    const res = await fetchWithTimeout(`${API_BASE}/notifications/unread-count/`, { cache: 'no-store' });
    if (!res.ok) return 0;
    const data = await res.json();
    return data.unread_count || 0;
  } catch {
    return 0;
  }
}

export async function markNotificationRead(id: string): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/notifications/${id}/read/`, { method: 'POST' });
  return await res.json();
}

export async function markAllNotificationsRead(): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/notifications/mark-all-read/`, { method: 'POST' });
  return await res.json();
}

// ==========================================
// Phase 6: System Reliability & Operations APIs
// ==========================================

export async function getServiceHealthRegistry(): Promise<any> {
  try {
    const res = await fetchWithTimeout(`${API_BASE}/health/services/`, { cache: 'no-store' });
    if (!res.ok) return { status: 'DEGRADED', services: [] };
    return await res.json();
  } catch {
    return { status: 'UNAVAILABLE', services: [] };
  }
}

export async function getHardwareMetrics(): Promise<any> {
  try {
    const res = await fetchWithTimeout(`${API_BASE}/health/resources/`, { cache: 'no-store' });
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

export async function getTaskExecutions(params?: { status?: string; task_type?: string; is_stuck?: boolean }): Promise<any[]> {
  try {
    let url = `${API_BASE}/core/tasks/`;
    const q: string[] = [];
    if (params?.status) q.push(`status=${params.status}`);
    if (params?.task_type) q.push(`task_type=${params.task_type}`);
    if (params?.is_stuck !== undefined) q.push(`is_stuck=${params.is_stuck}`);
    if (q.length > 0) url += `?${q.join('&')}`;

    const res = await fetchWithTimeout(url, { cache: 'no-store' }, 15000);
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}

export async function cancelTaskExecution(taskId: string): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/core/tasks/${taskId}/cancel/`, { method: 'POST' });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to cancel task');
  }
  return await res.json();
}

export async function triggerTaskRecovery(timeoutMinutes: number = 45): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/core/tasks/recover/`, {
    method: 'POST',
    body: JSON.stringify({ timeout_minutes: timeoutMinutes }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Task recovery failed');
  }
  return await res.json();
}

export async function getSystemIncidents(params?: { status?: string; severity?: string; category?: string }): Promise<any[]> {
  try {
    let url = `${API_BASE}/core/incidents/`;
    const q: string[] = [];
    if (params?.status) q.push(`status=${params.status}`);
    if (params?.severity) q.push(`severity=${params.severity}`);
    if (params?.category) q.push(`category=${params.category}`);
    if (q.length > 0) url += `?${q.join('&')}`;

    const res = await fetchWithTimeout(url, { cache: 'no-store' }, 15000);
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}

export async function acknowledgeSystemIncident(id: string): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/core/incidents/${id}/acknowledge/`, { method: 'POST' });
  if (!res.ok) throw new Error('Failed to acknowledge incident');
  return await res.json();
}

export async function resolveSystemIncident(id: string, notes: string = ''): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/core/incidents/${id}/resolve/`, {
    method: 'POST',
    body: JSON.stringify({ notes }),
  });
  if (!res.ok) throw new Error('Failed to resolve incident');
  return await res.json();
}

// ==========================================
// PHASE 7: AUTONOMOUS INTELLIGENCE API METHODS
// ==========================================

export async function getChannelIntelligenceReport(channelId?: string, days: number = 28): Promise<any> {
  try {
    const url = channelId 
      ? `${API_BASE}/intelligence/report/?channel_id=${channelId}&days=${days}`
      : `${API_BASE}/intelligence/report/?days=${days}`;
    const res = await fetchWithTimeout(url, { cache: 'no-store' }, 15000);
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

export async function generateChannelIntelligenceReport(channelId?: string, days: number = 28): Promise<any> {
  const url = `${API_BASE}/intelligence/report/`;
  const res = await fetchWithTimeout(url, {
    method: 'POST',
    body: JSON.stringify({ channel_id: channelId, days }),
  });
  if (!res.ok) throw new Error('Failed to generate intelligence report');
  return await res.json();
}

export async function getContentPerformanceAnalyses(channelId?: string): Promise<any[]> {
  try {
    const url = channelId 
      ? `${API_BASE}/intelligence/content-performance/?channel_id=${channelId}`
      : `${API_BASE}/intelligence/content-performance/`;
    const res = await fetchWithTimeout(url, { cache: 'no-store' }, 15000);
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}

export async function getTopicOpportunities(channelId?: string): Promise<any[]> {
  try {
    const url = channelId 
      ? `${API_BASE}/intelligence/topics/?channel_id=${channelId}`
      : `${API_BASE}/intelligence/topics/`;
    const res = await fetchWithTimeout(url, { cache: 'no-store' }, 15000);
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}

export async function generateTopicOpportunities(channelId?: string, limit: number = 5): Promise<any[]> {
  const res = await fetchWithTimeout(`${API_BASE}/intelligence/topics/`, {
    method: 'POST',
    body: JSON.stringify({ channel_id: channelId, limit }),
  });
  if (!res.ok) throw new Error('Failed to generate topic opportunities');
  return await res.json();
}

export async function convertTopicOpportunityToDraft(opportunityId: string, channelId?: string): Promise<any> {
  const url = channelId 
    ? `${API_BASE}/intelligence/topics/${opportunityId}/convert/?channel_id=${channelId}`
    : `${API_BASE}/intelligence/topics/${opportunityId}/convert/`;
  const res = await fetchWithTimeout(url, { method: 'POST' });
  if (!res.ok) throw new Error('Failed to convert opportunity to video draft');
  return await res.json();
}

export async function getStrategyRecommendations(channelId?: string): Promise<any[]> {
  try {
    const url = channelId 
      ? `${API_BASE}/intelligence/strategy/?channel_id=${channelId}`
      : `${API_BASE}/intelligence/strategy/`;
    const res = await fetchWithTimeout(url, { cache: 'no-store' }, 15000);
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}

export async function generateStrategyRecommendations(channelId?: string): Promise<any[]> {
  const res = await fetchWithTimeout(`${API_BASE}/intelligence/strategy/`, {
    method: 'POST',
    body: JSON.stringify({ channel_id: channelId }),
  });
  if (!res.ok) throw new Error('Failed to generate strategy recommendations');
  return await res.json();
}

export async function analyzeTitle(title: string): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/intelligence/title-analysis/`, {
    method: 'POST',
    body: JSON.stringify({ title }),
  });
  if (!res.ok) throw new Error('Failed to analyze title');
  return await res.json();
}

export async function analyzeThumbnail(imagePath: string): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/intelligence/thumbnail-analysis/`, {
    method: 'POST',
    body: JSON.stringify({ image_path: imagePath }),
  });
  if (!res.ok) throw new Error('Failed to analyze thumbnail');
  return await res.json();
}

export async function getOptimizationExperiments(channelId?: string): Promise<any[]> {
  try {
    const url = channelId 
      ? `${API_BASE}/intelligence/experiments/?channel_id=${channelId}`
      : `${API_BASE}/intelligence/experiments/`;
    const res = await fetchWithTimeout(url, { cache: 'no-store' }, 15000);
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}

export async function createOptimizationExperiment(data: any): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/intelligence/experiments/`, {
    method: 'POST',
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error('Failed to create optimization experiment');
  return await res.json();
}

export async function concludeOptimizationExperiment(experimentId: string, channelId?: string): Promise<any> {
  const url = channelId
    ? `${API_BASE}/intelligence/experiments/${experimentId}/conclude/?channel_id=${channelId}`
    : `${API_BASE}/intelligence/experiments/${experimentId}/conclude/`;
  const res = await fetchWithTimeout(url, { method: 'POST' });
  if (!res.ok) throw new Error('Failed to conclude experiment');
  return await res.json();
}

export async function getPublishingTimeAnalysis(channelId?: string): Promise<any> {
  try {
    const url = channelId 
      ? `${API_BASE}/intelligence/publishing-times/?channel_id=${channelId}`
      : `${API_BASE}/intelligence/publishing-times/`;
    const res = await fetchWithTimeout(url, { cache: 'no-store' }, 15000);
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

export async function getRecommendationOutcomes(channelId?: string): Promise<any[]> {
  try {
    const url = channelId 
      ? `${API_BASE}/intelligence/outcomes/?channel_id=${channelId}`
      : `${API_BASE}/intelligence/outcomes/`;
    const res = await fetchWithTimeout(url, { cache: 'no-store' }, 15000);
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}

export async function recordRecommendationDecision(
  recommendationId: string, 
  decision: 'ACCEPTED' | 'REJECTED' | 'MODIFIED', 
  notes?: string,
  channelId?: string
): Promise<any> {
  const url = channelId
    ? `${API_BASE}/intelligence/outcomes/${encodeURIComponent(recommendationId)}/decision/?channel_id=${channelId}`
    : `${API_BASE}/intelligence/outcomes/${encodeURIComponent(recommendationId)}/decision/`;
  const res = await fetchWithTimeout(url, {
    method: 'POST',
    body: JSON.stringify({ decision, notes }),
  });
  if (!res.ok) throw new Error('Failed to record decision');
  return await res.json();
}

export async function evaluateRecommendationOutcome(
  recommendationId: string,
  metrics?: any,
  channelId?: string
): Promise<any> {
  const url = channelId
    ? `${API_BASE}/intelligence/outcomes/${encodeURIComponent(recommendationId)}/evaluate/?channel_id=${channelId}`
    : `${API_BASE}/intelligence/outcomes/${encodeURIComponent(recommendationId)}/evaluate/`;
  const res = await fetchWithTimeout(url, {
    method: 'POST',
    body: JSON.stringify({ metrics }),
  });
  if (!res.ok) throw new Error('Failed to evaluate outcome');
  return await res.json();
}

export async function getLearningWeights(channelId?: string): Promise<any> {
  try {
    const url = channelId 
      ? `${API_BASE}/intelligence/learning-weights/?channel_id=${channelId}`
      : `${API_BASE}/intelligence/learning-weights/`;
    const res = await fetchWithTimeout(url, { cache: 'no-store' }, 15000);
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

export async function resetLearningWeights(channelId?: string): Promise<any> {
  const url = channelId 
    ? `${API_BASE}/intelligence/learning-weights/?channel_id=${channelId}`
    : `${API_BASE}/intelligence/learning-weights/`;
  const res = await fetchWithTimeout(url, { method: 'POST' });
  if (!res.ok) throw new Error('Failed to reset learning weights');
  return await res.json();
}

export async function getMultiChannelComparison(): Promise<any> {
  try {
    const res = await fetchWithTimeout(`${API_BASE}/intelligence/multichannel/`, { cache: 'no-store' });
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

// ==========================================
// PHASE 8: AUTHENTICATION & WORKSPACE ONBOARDING
// ==========================================

export async function loginUser(credentials: { username: string; password: string }): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/auth/token/`, {
    method: 'POST',
    body: JSON.stringify(credentials),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Invalid username or password.');
  }
  const data = await res.json();
  if (typeof window !== 'undefined' && data.access) {
    localStorage.setItem('tubepilot_access_token', data.access);
    localStorage.setItem('tubepilot_refresh_token', data.refresh);
  }
  return data;
}

export async function registerUser(payload: {
  username: string;
  email: string;
  password: string;
  organization_name?: string;
}): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/auth/register/`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    const msg = err.username?.[0] || err.email?.[0] || err.password?.[0] || err.detail || 'Registration failed.';
    throw new Error(msg);
  }
  return await res.json();
}

export async function logoutUser(): Promise<void> {
  try {
    const refresh = typeof window !== 'undefined' ? localStorage.getItem('tubepilot_refresh_token') : null;
    if (refresh) {
      await fetchWithTimeout(`${API_BASE}/auth/logout/`, {
        method: 'POST',
        body: JSON.stringify({ refresh_token: refresh }),
      });
    }
  } catch {
    // Graceful logout
  } finally {
    if (typeof window !== 'undefined') {
      localStorage.removeItem('tubepilot_access_token');
      localStorage.removeItem('tubepilot_refresh_token');
      localStorage.removeItem('tubepilot_org_id');
    }
  }
}

export async function getAuthProfile(): Promise<any> {
  try {
    const res = await fetchWithTimeout(`${API_BASE}/accounts/me/`, { cache: 'no-store' });
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

export async function getUserOrganizations(): Promise<any[]> {
  try {
    const res = await fetchWithTimeout(`${API_BASE}/accounts/organizations/`, { cache: 'no-store' });
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}

export async function createOrganizationWorkspace(name: string): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/accounts/organizations/`, {
    method: 'POST',
    body: JSON.stringify({ name }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.name?.[0] || err.detail || 'Failed to create workspace');
  }
  return await res.json();
}

export async function getOrganizationMembers(orgId: string): Promise<any[]> {
  try {
    const res = await fetchWithTimeout(`${API_BASE}/accounts/organizations/${orgId}/members/`, { cache: 'no-store' });
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : (data.results || []);
  } catch {
    return [];
  }
}

export async function inviteOrganizationMember(
  orgId: string,
  payload: { username_or_email: string; role: string; can_approve_videos?: boolean }
): Promise<any> {
  const res = await fetchWithTimeout(`${API_BASE}/accounts/organizations/${orgId}/members/`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || err.username_or_email?.[0] || 'Failed to invite member');
  }
  return await res.json();
}
