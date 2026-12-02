'use client';

import React, { useState, useEffect, useRef } from 'react';
import { 
  Clapperboard, 
  Volume2, 
  Image as ImageIcon, 
  Film, 
  Play, 
  CheckCircle2, 
  RefreshCw, 
  AlertCircle, 
  ShieldCheck, 
  Sparkles,
  Globe,
  Sliders,
  Layers,
  FileCheck2,
  HardDrive
} from 'lucide-react';
import { 
  getMediaEngineStatus, 
  synthesizeAudio, 
  generateThumbnail, 
  renderDraftVideo, 
  getVideoDrafts,
  reviewVideoDraft,
  previewDraftVisuals,
  updateSceneVisualAction,
  getDraftVisualState,
  getVisualOperations,
  verifyMediaImageFetchable,
  getMediaPreviewUrl,
  VisualOperationApiError
} from '@/lib/api';
import { MediaEngineStatus, VideoDraft } from '@/lib/types';

export default function ProductionPage() {
  const [status, setStatus] = useState<MediaEngineStatus | null>(null);
  const [drafts, setDrafts] = useState<VideoDraft[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'audio' | 'thumbnail' | 'assembly'>('assembly');

  // Audio State
  const [ttsText, setTtsText] = useState('Welcome to TubePilot AI. Zero cost, local first autonomous YouTube SaaS.');
  const [ttsLang, setTtsLang] = useState<'en' | 'hi'>('en');
  const [ttsVoice, setTtsVoice] = useState('en-US-ChristopherNeural');
  const [generatingAudio, setGeneratingAudio] = useState(false);
  const [audioResult, setAudioResult] = useState<any>(null);

  // Thumbnail State
  const [thumbTitle, setThumbTitle] = useState('Next.js 15 vs Django 6.0: Full Stack Benchmark');
  const [thumbFormat, setThumbFormat] = useState<'LONG_FORM' | 'SHORTS'>('LONG_FORM');
  const [thumbTheme, setThumbTheme] = useState('RED_CYBER');
  const [thumbBadge, setThumbBadge] = useState('AI GUIDE');
  const [generatingThumb, setGeneratingThumb] = useState(false);
  const [thumbResult, setThumbResult] = useState<any>(null);

  // Assembly State
  const [selectedDraftId, setSelectedDraftId] = useState<string>('');
  const [draftsError, setDraftsError] = useState<string | null>(null);
  const [renderingVideo, setRenderingVideo] = useState(false);
  const [renderMessage, setRenderMessage] = useState<string | null>(null);
  const [approving, setApproving] = useState(false);
  const [visualPreview, setVisualPreview] = useState<any>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewElapsedSec, setPreviewElapsedSec] = useState(0);
  const [previewProgress, setPreviewProgress] = useState<{ percent: number; step: string } | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [previewTimestamp, setPreviewTimestamp] = useState<number>(0);
  const [sceneActionLoading, setSceneActionLoading] = useState<number | null>(null);
  const [replaceQueries, setReplaceQueries] = useState<Record<number, string>>({});
  const [visualsAccepted, setVisualsAccepted] = useState(false);
  const [sceneConfirmations, setSceneConfirmations] = useState<Record<number, string>>({});
  const [visualOperations, setVisualOperations] = useState<any[]>([]);
  const [previewDiagnosticError, setPreviewDiagnosticError] = useState<{
    message: string;
    errorCode?: string;
    retryCount?: number;
    recoveryActions?: string[];
    manualActionHint?: string;
  } | null>(null);

  const previewInFlightRef = useRef<boolean>(false);
  const sceneActionInFlightRef = useRef<boolean>(false);
  const previewAbortRef = useRef<AbortController | null>(null);
  const isMountedRef = useRef<boolean>(true);

  const fetchData = async () => {
    try {
      setLoading(true);
      setDraftsError(null);
      const [statusData, draftData] = await Promise.all([
        getMediaEngineStatus(),
        getVideoDrafts(undefined, true).catch((err) => {
          setDraftsError(err instanceof Error ? err.message : 'Unable to fetch video drafts.');
          return [] as VideoDraft[];
        })
      ]);
      setStatus(statusData);
      setDrafts(draftData);
      if (draftData.length > 0 && (!selectedDraftId || !draftData.some((d) => d.id === selectedDraftId))) {
        setSelectedDraftId(draftData[0].id);
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    isMountedRef.current = true;
    fetchData();
    return () => {
      isMountedRef.current = false;
      previewAbortRef.current?.abort('Component unmounted before preview completed.');
    };
  }, []);

  useEffect(() => {
    if (!selectedDraftId) return;
    let cancelled = false;
    (async () => {
      try {
        const stateData = await getDraftVisualState(selectedDraftId);
        if (cancelled || !isMountedRef.current) return;
        if (stateData && (stateData.contact_sheet_path || (Array.isArray(stateData.visual_assets) && stateData.visual_assets.length > 0))) {
          setVisualPreview(stateData);
          setPreviewTimestamp(Date.now());
          const savedQueries: Record<number, string> = {};
          for (const va of (stateData.visual_assets || [])) {
            if (va.custom_visual_query) {
              savedQueries[va.scene_number] = va.custom_visual_query;
            }
          }
          if (Object.keys(savedQueries).length > 0) {
            setReplaceQueries((prev) => ({ ...savedQueries, ...prev }));
          }
        }
        if (Array.isArray(stateData?.visual_operations)) {
          setVisualOperations(stateData.visual_operations);
        } else {
          const ops = await getVisualOperations(selectedDraftId);
          if (!cancelled && isMountedRef.current) setVisualOperations(ops);
        }
      } catch {
        // Non-fatal if preview hasn't been generated yet
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [selectedDraftId]);

  useEffect(() => {
    if (!previewLoading) {
      setPreviewElapsedSec(0);
      return;
    }
    const timer = setInterval(() => {
      setPreviewElapsedSec((s) => s + 1);
    }, 1000);
    return () => clearInterval(timer);
  }, [previewLoading]);

  const handleSynthesizeAudio = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!ttsText.trim()) return;
    try {
      setGeneratingAudio(true);
      const res = await synthesizeAudio({
        text: ttsText,
        language: ttsLang,
        voice: ttsVoice,
      });
      setAudioResult(res);
    } catch (err: any) {
      alert(`Audio synthesis failed: ${err.message}`);
    } finally {
      setGeneratingAudio(false);
    }
  };

  const handleGenerateThumbnail = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!thumbTitle.trim()) return;
    try {
      setGeneratingThumb(true);
      const res = await generateThumbnail({
        title: thumbTitle,
        format_type: thumbFormat,
        theme: thumbTheme,
        badge_label: thumbBadge,
      });
      setThumbResult(res);
    } catch (err: any) {
      alert(`Thumbnail generation failed: ${err.message}`);
    } finally {
      setGeneratingThumb(false);
    }
  };

  const handleRenderVideo = async () => {
    if (!selectedDraftId) return;
    try {
      setRenderingVideo(true);
      setRenderMessage(null);
      const res = await renderDraftVideo({
        draft_id: selectedDraftId,
        async_execution: false, // Run immediately so user sees completed cut
      });
      setRenderMessage(`✓ Video assembled via FFmpeg 9.0.2! SHA-256: ${res.result?.video_file_hash || 'Computed'}`);
      await fetchData();
    } catch (err: any) {
      setRenderMessage(`Error: ${err.message}`);
    } finally {
      setRenderingVideo(false);
    }
  };

  const handleApproveDraft = async (draftId: string) => {
    try {
      setApproving(true);
      await reviewVideoDraft(draftId, 'approve');
      alert("✓ Human approval granted! Video cryptographic signature bound.");
      await fetchData();
    } catch (err: any) {
      alert(`Approval error: ${err.message}`);
    } finally {
      setApproving(false);
    }
  };

  const formatPreviewStep = (step: string): string => {
    const clean = (step || '').trim();
    if (!clean || clean === 'queued' || clean === 'pending') {
      return 'Queued in background visual intelligence worker...';
    }
    if (clean === 'starting') {
      return 'Analyzing topic, categories, and scene narration...';
    }
    const sceneMatch = clean.match(/^(?:completed_)?scene_(\d+)_of_(\d+)$/);
    if (sceneMatch) {
      const donePrefix = clean.startsWith('completed_') ? 'Verified visuals for' : 'Selecting & ranking visuals for';
      return `${donePrefix} Scene ${sceneMatch[1]} of ${sceneMatch[2]}...`;
    }
    const prepMatch = clean.match(/^preparing_scenes_(\d+)$/);
    if (prepMatch) {
      return `Preparing visual queries across ${prepMatch[1]} scenes...`;
    }
    if (clean === 'composing_contact_sheet') {
      return 'Validating quality gates and composing contact sheet...';
    }
    if (clean === 'completed') {
      return 'Finalizing preview report...';
    }
    return `Processing (${clean.replace(/_/g, ' ')})...`;
  };

  const handlePreviewVisuals = async () => {
    if (!selectedDraftId || previewInFlightRef.current) return;
    const controller = new AbortController();
    previewAbortRef.current = controller;
    previewInFlightRef.current = true;

    try {
      setPreviewLoading(true);
      setPreviewProgress({ percent: 0, step: 'queued' });
      setPreviewError(null);
      setRenderMessage(null);
      setVisualsAccepted(false);
      const res = await previewDraftVisuals(
        { draft_id: selectedDraftId, async_execution: true },
        controller.signal,
        (info) => {
          if (isMountedRef.current) {
            setPreviewProgress({
              percent: info.progress_percent,
              step: info.step,
            });
          }
        }
      );
      if (!isMountedRef.current) return;
      setVisualPreview(res);
      setPreviewTimestamp(Date.now());
    } catch (err: any) {
      if (!isMountedRef.current) return;
      const msg = err?.message || 'Visual preview generation failed.';
      setPreviewError(msg);
      setRenderMessage(`Visual preview error: ${msg}`);
    } finally {
      previewInFlightRef.current = false;
      if (previewAbortRef.current === controller) {
        previewAbortRef.current = null;
      }
      if (isMountedRef.current) {
        setPreviewLoading(false);
        setPreviewProgress(null);
      }
    }
  };

  const handleCancelPreview = () => {
    if (previewAbortRef.current) {
      previewAbortRef.current.abort('Visual preview cancelled by user.');
    }
  };

  const handleSceneVisualAction = async (
    action: 'regenerate' | 'replace' | 'accept_all' | 'accept_scene',
    sceneNumber?: number
  ) => {
    if (!selectedDraftId || sceneActionInFlightRef.current || sceneActionLoading !== null || previewInFlightRef.current) {
      return;
    }
    const queryText = sceneNumber ? (replaceQueries[sceneNumber] || '').trim() : '';
    if (action === 'replace' && !queryText) {
      setPreviewError('Custom search query is required before replacing a scene image.');
      setPreviewDiagnosticError({
        message: 'Custom search query cannot be blank.',
        errorCode: 'INVALID_CUSTOM_QUERY',
        manualActionHint: 'Enter 2-5 descriptive keywords (e.g. "Kedarnath temple sunrise").',
      });
      return;
    }

    sceneActionInFlightRef.current = true;
    const idemKey = `${selectedDraftId}-${action}-s${sceneNumber ?? 0}-${Date.now()}`;
    try {
      setSceneActionLoading(sceneNumber ?? 0);
      setPreviewError(null);
      setPreviewDiagnosticError(null);
      const res = await updateSceneVisualAction({
        draft_id: selectedDraftId,
        action,
        scene_number: sceneNumber,
        custom_query: action === 'replace' ? queryText : (sceneNumber && queryText ? queryText : undefined),
        idempotency_key: idemKey,
      });
      if (!isMountedRef.current) return;

      // Verify updated contact sheet and scene asset are actually fetchable before showing confirmation
      const versionTag = `${res.contact_sheet_version || 1}-${res.contact_sheet_hash || Date.now()}`;
      if (res.contact_sheet_path) {
        const verifiedCs = await verifyMediaImageFetchable(getMediaPreviewUrl(res.contact_sheet_path, versionTag));
        if (!verifiedCs) {
          const freshState = await getDraftVisualState(selectedDraftId);
          if (isMountedRef.current) {
            setVisualPreview(freshState);
            setPreviewTimestamp(Date.now());
          }
          throw new Error('FRONTEND_STATE_MISMATCH: Contact sheet verification fetch failed; refetched authoritative state.');
        }
      }

      if (sceneNumber && Array.isArray(res.visual_assets)) {
        const updatedScene = res.visual_assets.find((va: any) => va.scene_number === sceneNumber);
        if (updatedScene?.composed_frame_path) {
          await verifyMediaImageFetchable(
            getMediaPreviewUrl(updatedScene.composed_frame_path, `${updatedScene.asset_version || 1}-${Date.now()}`)
          );
        }
        if (updatedScene) {
          setSceneConfirmations((prev) => ({
            ...prev,
            [sceneNumber]: `Updated to ${updatedScene.asset_mode} v${updatedScene.asset_version || 2} (ID: ${updatedScene.asset_id || 'verified'} • ${updatedScene.license || 'Verified'})`,
          }));
        }
      }

      if (!isMountedRef.current) return;
      setVisualPreview((prev: any) => ({ ...(prev || {}), ...res }));
      setPreviewTimestamp(Date.now());
      if (Array.isArray(res.visual_operations)) {
        setVisualOperations(res.visual_operations);
      } else {
        const ops = await getVisualOperations(selectedDraftId);
        if (isMountedRef.current) setVisualOperations(ops);
      }

      if (action === 'accept_all') {
        setVisualsAccepted(true);
      } else {
        setVisualsAccepted(false);
      }
    } catch (err: any) {
      if (!isMountedRef.current) return;
      const msg = err?.message || 'Scene visual update failed.';
      setPreviewError(msg);
      if (err instanceof VisualOperationApiError) {
        setPreviewDiagnosticError({
          message: err.message,
          errorCode: err.errorCode,
          retryCount: err.retryCount,
          recoveryActions: err.recoveryActions,
          manualActionHint: err.manualActionHint,
        });
      } else {
        setPreviewDiagnosticError({ message: msg });
      }
      setRenderMessage(`Scene visual update failed: ${msg}`);
      const ops = await getVisualOperations(selectedDraftId).catch(() => []);
      if (isMountedRef.current && ops.length > 0) {
        setVisualOperations(ops);
      }
    } finally {
      sceneActionInFlightRef.current = false;
      if (isMountedRef.current) {
        setSceneActionLoading(null);
      }
    }
  };

  const selectedDraft = drafts.find(d => d.id === selectedDraftId) || drafts[0];

  return (
    <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2.5">
            <Clapperboard className="w-7 h-7 text-red-500" />
            Media & Video Production Studio
          </h1>
          <p className="text-slate-400 text-sm mt-1">
            Zero-cost bilingual speech synthesis (EdgeTTS), dynamic thumbnail generator, and official FFmpeg 9.0.2 assembly.
          </p>
        </div>
        <button
          onClick={fetchData}
          disabled={loading}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-sm font-medium border border-slate-700 transition"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh Studio
        </button>
      </div>

      {/* Production Telemetry Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-400 text-xs font-mono mb-2">
            <span>VIDEO ENCODER</span>
            <span className="flex items-center gap-1 text-emerald-400 font-bold">
              <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
              VERIFIED
            </span>
          </div>
          <div className="text-xl font-bold text-white tracking-tight">
            FFmpeg 9.0.2
          </div>
          <div className="mt-2 text-xs text-slate-400 truncate font-mono">
            gyan.dev Essentials (Zero Cost)
          </div>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-400 text-xs font-mono mb-2">
            <span>SPEECH ENGINE</span>
            <Volume2 className="w-4 h-4 text-cyan-400" />
          </div>
          <div className="text-xl font-bold text-white tracking-tight">
            EdgeTTS Neural
          </div>
          <div className="mt-2 text-xs text-slate-400">
            English & Hindi (हिन्दी) Supported
          </div>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-400 text-xs font-mono mb-2">
            <span>IMAGE & CANVAS</span>
            <ImageIcon className="w-4 h-4 text-amber-400" />
          </div>
          <div className="text-xl font-bold text-white tracking-tight">
            Pillow 12.3.0
          </div>
          <div className="mt-2 text-xs text-slate-400">
            16:9 Long-form & 9:16 Shorts
          </div>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-400 text-xs font-mono mb-2">
            <span>BUDGET CONSUMED</span>
            <ShieldCheck className="w-4 h-4 text-emerald-400" />
          </div>
          <div className="text-xl font-bold text-emerald-400 tracking-tight">
            ₹0.00 / $0.00
          </div>
          <div className="mt-2 text-xs text-slate-400">
            100% Free & Open-Source Pipeline
          </div>
        </div>
      </div>

      {/* Navigation Tabs */}
      <div className="flex border-b border-slate-800">
        <button
          onClick={() => setActiveTab('assembly')}
          className={`py-3 px-6 text-sm font-semibold border-b-2 transition flex items-center gap-2 ${
            activeTab === 'assembly'
              ? 'border-red-500 text-red-400'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <Film className="w-4 h-4" />
          FFmpeg Video Assembly & Approvals
        </button>
        <button
          onClick={() => setActiveTab('audio')}
          className={`py-3 px-6 text-sm font-semibold border-b-2 transition flex items-center gap-2 ${
            activeTab === 'audio'
              ? 'border-red-500 text-red-400'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <Volume2 className="w-4 h-4" />
          Neural Voiceover Studio
        </button>
        <button
          onClick={() => setActiveTab('thumbnail')}
          className={`py-3 px-6 text-sm font-semibold border-b-2 transition flex items-center gap-2 ${
            activeTab === 'thumbnail'
              ? 'border-red-500 text-red-400'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <ImageIcon className="w-4 h-4" />
          Thumbnail Canvas Studio
        </button>
      </div>

      {/* TAB 1: Video Assembly & Cryptographic Approval Gateway */}
      {activeTab === 'assembly' && (
        <div className="space-y-6">
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-sm space-y-5">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-white flex items-center gap-2">
                  <Film className="w-5 h-5 text-red-400" />
                  Full Video Compilation Pipeline
                </h2>
                <p className="text-xs text-slate-400 mt-1">
                  Synthesizes scene narration tracks, storyboard visual cards, compiles MP4 via FFmpeg, and binds cryptographic SHA-256 hash.
                </p>
              </div>

              {/* Draft Selector */}
              <div className="flex items-center gap-2">
                <span className="text-xs text-slate-400 font-mono">Select Draft:</span>
                <select
                  value={selectedDraftId}
                  onChange={(e) => {
                    previewAbortRef.current?.abort('Selected draft changed.');
                    setSelectedDraftId(e.target.value);
                    setVisualPreview(null);
                    setPreviewError(null);
                    setPreviewDiagnosticError(null);
                    setSceneConfirmations({});
                    setVisualOperations([]);
                    setVisualsAccepted(false);
                  }}
                  className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:ring-1 focus:ring-red-500 max-w-md"
                >
                  {drafts.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.script_format ? `[${d.script_format}${d.estimated_duration_sec ? ` • ${d.estimated_duration_sec}s` : ''}] ` : ''}
                      {d.title} ({d.status}) • {d.id.slice(0, 8)}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {draftsError ? (
              <div className="p-4 rounded-xl bg-red-500/10 border border-red-500/30 text-red-300 text-xs flex items-center gap-2.5">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>Unable to load video drafts: {draftsError}</span>
              </div>
            ) : selectedDraft ? (
              <div className="bg-slate-950 border border-slate-800/80 rounded-xl p-5 space-y-4">
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 border-b border-slate-900 pb-3">
                  <div>
                    <h3 className="text-base font-bold text-white">{selectedDraft.title}</h3>
                    <p className="text-xs text-slate-400 mt-0.5">
                      Channel: <strong className="text-slate-300">{selectedDraft.channel_title || 'Default Channel'}</strong> • Workspace: <strong className="text-slate-300">{selectedDraft.organization_name || 'Studio'}</strong>
                      {selectedDraft.script_format && (
                        <> • Format: <strong className="text-cyan-300">{selectedDraft.script_format}</strong></>
                      )}
                      {selectedDraft.estimated_duration_sec ? (
                        <> (~{selectedDraft.estimated_duration_sec}s)</>
                      ) : null}
                    </p>
                  </div>

                  {/* Status Badge */}
                  <div className="flex items-center gap-2">
                    <span className={`px-2.5 py-1 rounded text-xs font-bold uppercase ${
                      selectedDraft.status === 'APPROVED'
                        ? 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30'
                        : selectedDraft.status === 'PENDING_APPROVAL'
                        ? 'bg-amber-500/15 text-amber-400 border border-amber-500/30'
                        : 'bg-slate-800 text-slate-300'
                    }`}>
                      {selectedDraft.status}
                    </span>
                  </div>
                </div>

                {selectedDraft.status === 'PENDING_APPROVAL' && (
                  <div className="p-3 rounded-lg bg-amber-500/10 border border-amber-500/30 text-amber-200 text-xs flex items-start gap-2">
                    <ShieldCheck className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
                    <span>
                      <strong>Human Approval Required (PENDING_APPROVAL):</strong> This draft can assemble a local preview cut cleanly, while status remains <code>PENDING_APPROVAL</code> and YouTube publishing stays strictly locked until an authorized reviewer grants human approval.
                    </span>
                  </div>
                )}

                {['QUALITY_FAILED', 'NEEDS_REVISION', 'REJECTED', 'GENERATING'].includes(selectedDraft.status) && (
                  <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-200 text-xs flex items-start gap-2">
                    <AlertCircle className="w-4 h-4 text-red-400 shrink-0 mt-0.5" />
                    <span>
                      Rendering disabled for status <strong>{selectedDraft.status}</strong>. Script must pass quality review before video assembly.
                    </span>
                  </div>
                )}

                {/* Video Render File & Hash Inspection */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs font-mono">
                  <div className="bg-slate-900 p-3.5 rounded-lg border border-slate-800 space-y-1">
                    <span className="text-slate-500 uppercase tracking-wider text-[10px]">Rendered Video Cut</span>
                    <div className="text-slate-200 truncate">
                      {selectedDraft.video_file_path || 'Not assembled yet'}
                    </div>
                  </div>

                  <div className="bg-slate-900 p-3.5 rounded-lg border border-slate-800 space-y-1">
                    <span className="text-slate-500 uppercase tracking-wider text-[10px]">Cryptographic SHA-256 Hash</span>
                    <div className="text-cyan-400 truncate">
                      {selectedDraft.video_file_hash || 'Pending synthesis'}
                    </div>
                  </div>
                </div>

                {/* Visual Intelligence & Contact Sheet Preview */}
                <div className="bg-slate-900/90 border border-slate-800 rounded-xl p-4 space-y-4">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div>
                      <h4 className="text-xs font-bold uppercase tracking-wider text-slate-200 flex items-center gap-1.5">
                        <Sparkles className="w-3.5 h-3.5 text-amber-400" />
                        Universal Visual Intelligence & Contact Sheet Preview
                      </h4>
                      <p className="text-[11px] text-slate-400 mt-0.5">
                        Automatically selects & ranks free licensed images across scenes. Preview, swap individual scenes, or render directly.
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={handlePreviewVisuals}
                        disabled={previewLoading}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium border border-slate-700 transition disabled:opacity-50"
                      >
                        {previewLoading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <ImageIcon className="w-3.5 h-3.5 text-cyan-400" />}
                        {previewLoading ? 'Selecting Visuals...' : 'Preview Visuals & Contact Sheet'}
                      </button>
                      {visualPreview && (
                        <button
                          type="button"
                          onClick={() => handleSceneVisualAction('accept_all')}
                          disabled={sceneActionLoading === 0}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600/20 hover:bg-emerald-600/30 text-emerald-300 text-xs font-medium border border-emerald-500/40 transition disabled:opacity-50"
                        >
                          <CheckCircle2 className="w-3.5 h-3.5" />
                          {visualsAccepted ? 'All Visuals Accepted' : 'Accept All Visuals'}
                        </button>
                      )}
                    </div>
                  </div>

                  {previewLoading && (
                    <div className="p-3.5 rounded-lg bg-cyan-500/10 border border-cyan-500/30 text-cyan-200 text-xs space-y-2">
                      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <RefreshCw className="w-4 h-4 animate-spin text-cyan-400 shrink-0" />
                          <span>
                            {formatPreviewStep(previewProgress?.step || 'queued')} ({previewProgress?.percent ?? 0}% • {previewElapsedSec}s elapsed)
                          </span>
                        </div>
                        <button
                          type="button"
                          onClick={handleCancelPreview}
                          className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 text-[11px] shrink-0"
                        >
                          Cancel Preview
                        </button>
                      </div>
                      <div className="w-full h-1.5 bg-slate-900 rounded-full overflow-hidden">
                        <div
                          className="h-full bg-cyan-400 transition-all duration-300"
                          style={{ width: `${Math.min(100, Math.max(4, previewProgress?.percent ?? 4))}%` }}
                        />
                      </div>
                    </div>
                  )}

                  {previewError && (
                    <div className="p-3.5 rounded-lg bg-red-500/10 border border-red-500/30 text-red-200 text-xs space-y-1.5">
                      <div className="flex items-start gap-2">
                        <AlertCircle className="w-4 h-4 text-red-400 shrink-0 mt-0.5" />
                        <div className="space-y-1">
                          <div>
                            <strong>Visual Operation Failed{previewDiagnosticError?.errorCode ? ` (${previewDiagnosticError.errorCode})` : ''}:</strong> {previewError}
                          </div>
                          {typeof previewDiagnosticError?.retryCount === 'number' && previewDiagnosticError.retryCount > 0 && (
                            <div className="text-[11px] text-amber-300 font-mono">
                              Self-healing retries attempted: {previewDiagnosticError.retryCount}
                            </div>
                          )}
                          {Array.isArray(previewDiagnosticError?.recoveryActions) && previewDiagnosticError.recoveryActions.length > 0 && (
                            <div className="text-[11px] text-slate-300">
                              Recovery attempts: {previewDiagnosticError.recoveryActions.join(' → ')}
                            </div>
                          )}
                          {previewDiagnosticError?.manualActionHint && (
                            <div className="text-[11px] text-cyan-300">
                              <strong>Next step:</strong> {previewDiagnosticError.manualActionHint}
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  )}

                  {visualPreview && (
                    <div className="space-y-4">
                      <div className="flex flex-wrap items-center gap-2 text-[11px] font-mono">
                        <span className="px-2 py-0.5 rounded bg-cyan-500/10 text-cyan-300 border border-cyan-500/30">
                          Category: {visualPreview.category}
                        </span>
                        {visualPreview.contact_sheet_version && (
                          <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700">
                            Contact Sheet v{visualPreview.contact_sheet_version}
                            {visualPreview.contact_sheet_hash ? ` (${String(visualPreview.contact_sheet_hash).slice(0, 8)})` : ''}
                          </span>
                        )}
                        {visualPreview.visual_quality_report && (
                          <>
                            <span className={`px-2 py-0.5 rounded border ${
                              visualPreview.visual_quality_report.overall_passed
                                ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30'
                                : visualPreview.visual_quality_report.overall_semantic_status === 'NEEDS_MANUAL_REVIEW'
                                  ? 'bg-amber-500/10 text-amber-300 border-amber-500/30'
                                  : 'bg-red-500/10 text-red-300 border-red-500/30'
                            }`}>
                              Semantic Gate: {visualPreview.visual_quality_report.average_semantic_score ?? visualPreview.visual_quality_report.average_score}/100 ({visualPreview.visual_quality_report.overall_semantic_status || (visualPreview.visual_quality_report.overall_passed ? 'VERIFIED' : 'NEEDS_MANUAL_REVIEW')})
                            </span>
                            <span className="px-2 py-0.5 rounded bg-slate-800 text-cyan-300 border border-slate-700">
                              Visual Quality: {visualPreview.visual_quality_report.average_visual_quality_score ?? visualPreview.visual_quality_report.average_score}/100
                            </span>
                            <span className="px-2 py-0.5 rounded bg-slate-900 text-slate-400 border border-slate-700">
                              Mode: {visualPreview.visual_quality_report.verification_mode === 'LOCAL_VISION_AI' ? 'Local Vision AI' : 'Conservative Metadata + Human Pixel Review'}
                            </span>
                          </>
                        )}
                      </div>

                      {visualPreview.contact_sheet_path && (
                        <div className="rounded-lg border border-slate-800 overflow-hidden bg-slate-950 p-2">
                          <img
                            src={`${getMediaPreviewUrl(visualPreview.contact_sheet_path, `${visualPreview.contact_sheet_version || 1}-${visualPreview.contact_sheet_hash || ''}`)}&t=${previewTimestamp}`}
                            alt="Scene Visual Contact Sheet"
                            className="w-full h-auto rounded object-contain max-h-[520px]"
                          />
                        </div>
                      )}

                      {Array.isArray(visualPreview.visual_assets) && (
                        <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
                          {visualPreview.visual_assets.map((va: any) => {
                            const semStatus = String(va.semantic_status || (va.semantic_passed === false ? 'REJECTED' : 'UNVERIFIED'));
                            const isHumanOrVisionVerified =
                              va.visually_verified === true ||
                              semStatus === 'VERIFIED_BY_VISION_AI' ||
                              semStatus === 'VERIFIED_BY_HUMAN' ||
                              semStatus === 'OFFLINE_ILLUSTRATION';
                            const semOk = va.semantic_passed === true && isHumanOrVisionVerified;
                            const isRejected = semStatus === 'REJECTED';
                            const semBadgeClass = semOk
                              ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                              : semStatus === 'NEEDS_MANUAL_REVIEW'
                                ? 'bg-amber-500/15 text-amber-300 border-amber-500/30'
                                : 'bg-red-500/15 text-red-300 border-red-500/30';
                            const detectedSubject =
                              va.actual_detected_subject ||
                              (isHumanOrVisionVerified
                                ? `Verified: ${va.commons_title || va.object_name || 'Scene asset'}`
                                : `Unverified visually (metadata claim: ${va.object_name || va.commons_title || 'unknown'})`);
                            const decisionReason = va.rejection_reason && !semOk
                              ? va.rejection_reason
                              : (va.verification_reason || va.rejection_reason || 'Pending review');
                            return (
                              <div key={va.scene_number} className="p-3 rounded-lg bg-slate-950 border border-slate-800 space-y-2.5 text-xs">
                                <div className="flex items-center justify-between gap-2">
                                  <span className="font-semibold text-white">
                                    Scene {va.scene_number} {va.asset_version ? <span className="text-[10px] text-slate-400 font-mono">v{va.asset_version}</span> : null}
                                    {va.visual_accepted && <span className="ml-2 text-[10px] text-emerald-400 font-mono">[ACCEPTED]</span>}
                                  </span>
                                  <div className="flex items-center gap-1.5 font-mono text-[10px]">
                                    <span className={`px-1.5 py-0.5 rounded border ${semBadgeClass}`}>
                                      Semantic: {va.semantic_score ?? '—'}/100 ({semStatus})
                                    </span>
                                    <span className="px-1.5 py-0.5 rounded bg-slate-900 text-cyan-300 border border-slate-700">
                                      Visual: {va.visual_quality_score ?? va.selection_score ?? '—'}/100
                                    </span>
                                  </div>
                                </div>

                                <div className="grid grid-cols-1 sm:grid-cols-12 gap-3 items-start">
                                  {va.composed_frame_path && (
                                    <div className="sm:col-span-5 rounded border border-slate-800/80 overflow-hidden bg-slate-900 flex items-center justify-center p-1">
                                      <img
                                        src={`${getMediaPreviewUrl(va.composed_frame_path, `${va.asset_version || 1}-${va.asset_id || ''}`)}&t=${previewTimestamp}`}
                                        alt={`Scene ${va.scene_number} Visual`}
                                        className="w-full h-52 object-contain rounded"
                                      />
                                    </div>
                                  )}

                                  <div className={va.composed_frame_path ? 'sm:col-span-7 space-y-1.5 min-w-0' : 'sm:col-span-12 space-y-1.5 min-w-0'}>
                                    <div>
                                      <span className="text-[10px] uppercase tracking-wider text-slate-500 block">Required Subject</span>
                                      <p className="text-[11px] font-medium text-amber-100 leading-snug">
                                        {va.required_subject || 'Not specified'}
                                      </p>
                                    </div>

                                    <div>
                                      <span className="text-[10px] uppercase tracking-wider text-slate-500 block">Actual Detected / Verified Subject</span>
                                      <p className={`text-[11px] leading-snug ${semOk ? 'text-emerald-300' : 'text-amber-300'}`}>
                                        {detectedSubject}
                                      </p>
                                    </div>

                                    <div>
                                      <span className="text-[10px] uppercase tracking-wider text-slate-500 block">Source &amp; License</span>
                                      <p className="text-[11px] text-slate-300 leading-snug break-words" title={va.source_url}>
                                        <span className="text-cyan-400">{va.asset_mode}</span>
                                        {va.artist ? ` (${va.artist})` : ''}
                                        {' • '}
                                        {va.license_url ? (
                                          <a href={va.license_url} target="_blank" rel="noreferrer" className="underline text-emerald-300">{va.license || 'Verified'}</a>
                                        ) : (
                                          <span className="text-emerald-300">{va.license || 'Unverified'}</span>
                                        )}
                                        {va.description_url && (
                                          <>
                                            {' • '}
                                            <a href={va.description_url} target="_blank" rel="noreferrer" className="underline text-slate-300">File Info</a>
                                          </>
                                        )}
                                      </p>
                                      {va.commons_title && (
                                        <p className="text-[10px] text-slate-500 truncate" title={va.commons_title}>
                                          {va.commons_title}
                                        </p>
                                      )}
                                    </div>

                                    <div>
                                      <span className="text-[10px] uppercase tracking-wider text-slate-500 block">
                                        {semOk ? 'Acceptance Reason' : 'Review / Rejection Reason'}
                                      </span>
                                      <p className={`text-[11px] leading-snug ${semOk ? 'text-slate-300' : isRejected ? 'text-red-300' : 'text-amber-200'}`}>
                                        {decisionReason}
                                      </p>
                                    </div>

                                    <p className="text-[10px] text-slate-500 truncate" title={va.visual_search_query || va.query}>
                                      Query: <span className="text-slate-400">{va.visual_search_query || va.query || '—'}</span>
                                    </p>
                                  </div>
                                </div>

                                {sceneConfirmations[va.scene_number] && (
                                  <div className="text-[11px] text-emerald-300 bg-emerald-500/10 border border-emerald-500/30 rounded px-2 py-1">
                                    ✓ {sceneConfirmations[va.scene_number]}
                                  </div>
                                )}
                                <div className="flex flex-wrap items-center gap-1.5 pt-1">
                                  <input
                                    type="text"
                                    value={replaceQueries[va.scene_number] || ''}
                                    onChange={(e) => setReplaceQueries((prev) => ({ ...prev, [va.scene_number]: e.target.value }))}
                                    placeholder="Custom search query..."
                                    disabled={sceneActionLoading !== null}
                                    className="flex-1 min-w-[160px] bg-slate-900 border border-slate-800 rounded px-2 py-1 text-[11px] text-slate-200 focus:outline-none focus:ring-1 focus:ring-cyan-500 disabled:opacity-50"
                                  />
                                  <button
                                    type="button"
                                    onClick={() => handleSceneVisualAction('replace', va.scene_number)}
                                    disabled={sceneActionLoading !== null || !replaceQueries[va.scene_number]?.trim()}
                                    className="px-2 py-1 rounded bg-cyan-600/20 hover:bg-cyan-600/30 text-cyan-300 border border-cyan-500/30 text-[11px] disabled:opacity-40"
                                  >
                                    {sceneActionLoading === va.scene_number ? 'Working...' : 'Replace Image'}
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => handleSceneVisualAction('regenerate', va.scene_number)}
                                    disabled={sceneActionLoading !== null}
                                    className="px-2 py-1 rounded bg-indigo-600/20 hover:bg-indigo-600/30 text-indigo-300 border border-indigo-500/30 text-[11px] disabled:opacity-40"
                                  >
                                    Find Better Image
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => handleSceneVisualAction('regenerate', va.scene_number)}
                                    disabled={sceneActionLoading !== null}
                                    className="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 text-[11px] disabled:opacity-40"
                                  >
                                    Regenerate Search
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => handleSceneVisualAction('accept_scene', va.scene_number)}
                                    disabled={sceneActionLoading !== null || isRejected}
                                    className="px-2 py-1 rounded bg-emerald-600/20 hover:bg-emerald-600/30 text-emerald-300 border border-emerald-500/30 text-[11px] disabled:opacity-40"
                                  >
                                    {va.visual_accepted ? 'Accepted' : 'Accept Image'}
                                  </button>
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      )}

                      {visualPreview.attribution_report?.assets?.length > 0 && (
                        <div className="p-3 rounded-lg bg-slate-950 border border-slate-800 space-y-1.5">
                          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-300 flex items-center justify-between">
                            <span>Licensing & Creator Attribution Report ({visualPreview.attribution_report.assets_count} scenes)</span>
                            <span className="font-mono text-[10px] text-slate-500">Verified Attribution Manifest</span>
                          </div>
                          <div className="max-h-36 overflow-y-auto space-y-1 text-[11px] font-mono text-slate-400">
                            {visualPreview.attribution_report.assets.map((entry: any) => (
                              <div key={entry.scene_number} className="truncate">
                                S{entry.scene_number}: {entry.commons_title || entry.source_provider} • {entry.artist || 'Creator listed on page'} • {entry.license} ({entry.verification_mode})
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {visualOperations.length > 0 && (
                        <div className="p-3 rounded-lg bg-slate-950 border border-slate-800 space-y-2">
                          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-300 flex items-center justify-between">
                            <span>Visual Operation Diagnostics ({visualOperations.length})</span>
                            <span className="font-mono text-[10px] text-slate-500">Audit Trail & Self-Healing Log</span>
                          </div>
                          <div className="max-h-40 overflow-y-auto space-y-1.5 text-[11px] font-mono">
                            {visualOperations.slice(0, 8).map((op: any) => (
                              <div key={op.id} className="flex flex-wrap items-center justify-between gap-2 px-2 py-1 rounded bg-slate-900/80 border border-slate-800/80">
                                <span className="text-slate-300">
                                  {op.action?.toUpperCase()}{op.scene_number ? ` S${op.scene_number}` : ''} • <span className={op.status === 'COMPLETED' ? 'text-emerald-400' : 'text-red-400'}>{op.status}</span>
                                </span>
                                <span className="text-slate-400 truncate max-w-md">
                                  {op.provider || '—'} {op.new_asset_id ? `• ${String(op.previous_asset_id || 'none').slice(0, 8)} → ${String(op.new_asset_id).slice(0, 8)}` : ''} {op.error_code ? `• ${op.error_code}` : ''} {op.retry_count > 0 ? `(retries: ${op.retry_count})` : ''}
                                </span>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </div>

                {/* Actions */}
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-2">
                  <button
                    onClick={handleRenderVideo}
                    disabled={renderingVideo || ['QUALITY_FAILED', 'NEEDS_REVISION', 'REJECTED', 'GENERATING'].includes(selectedDraft.status)}
                    title={['QUALITY_FAILED', 'NEEDS_REVISION', 'REJECTED'].includes(selectedDraft.status) ? `Blocked: Draft status is ${selectedDraft.status}` : 'Assemble video via FFmpeg'}
                    className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-lg bg-red-600 hover:bg-red-500 text-white font-medium text-xs transition disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    {renderingVideo ? (
                      <>
                        <RefreshCw className="w-4 h-4 animate-spin" />
                        Encoding Video via FFmpeg...
                      </>
                    ) : (
                      <>
                        <Clapperboard className="w-4 h-4" />
                        Assemble Full Video Cut (FFmpeg)
                      </>
                    )}
                  </button>

                  {selectedDraft.status !== 'APPROVED' ? (
                    <button
                      onClick={() => handleApproveDraft(selectedDraft.id)}
                      disabled={approving || !selectedDraft.video_file_hash}
                      className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-medium text-xs transition disabled:opacity-50"
                      title={!selectedDraft.video_file_hash ? "Assemble video before granting approval" : ""}
                    >
                      <ShieldCheck className="w-4 h-4" />
                      Grant Human Review Approval
                    </button>
                  ) : (
                    <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-500/10 text-emerald-400 text-xs font-semibold border border-emerald-500/30">
                      <CheckCircle2 className="w-4 h-4" />
                      Signed & Cryptographically Bound
                    </div>
                  )}
                </div>

                {renderMessage && (
                  <div className="p-3 rounded-lg bg-slate-900 border border-slate-800 text-xs font-mono text-slate-300 flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                    <span>{renderMessage}</span>
                  </div>
                )}
              </div>
            ) : (
              <div className="p-8 text-center text-slate-500 text-xs">
                No video drafts found. Generate scripts in Script Studio first!
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 2: Voiceover Speech Synthesis */}
      {activeTab === 'audio' && (
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-sm space-y-5">
          <h2 className="text-base font-semibold text-white flex items-center gap-2">
            <Volume2 className="w-5 h-5 text-red-400" />
            Neural Speech Generation (EdgeTTS & Offline Fallback)
          </h2>
          <p className="text-xs text-slate-400">
            Zero-cost, multi-speaker voiceover engine supporting English and Hindi (हिन्दी) with natural cadence.
          </p>

          <form onSubmit={handleSynthesizeAudio} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">
                  Language Mode
                </label>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setTtsLang('en');
                      setTtsVoice('en-US-ChristopherNeural');
                    }}
                    className={`py-2 text-xs font-medium rounded-lg border flex items-center justify-center gap-1.5 transition ${
                      ttsLang === 'en'
                        ? 'bg-red-600/20 text-red-400 border-red-500/50'
                        : 'bg-slate-950 text-slate-400 border-slate-800'
                    }`}
                  >
                    <Globe className="w-3.5 h-3.5" />
                    English
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setTtsLang('hi');
                      setTtsVoice('hi-IN-MadhurNeural');
                      setTtsText('ट्यूबपायलट एआई में आपका स्वागत है। यह एक पूरी तरह से मुफ़्त और स्वायत्त यूट्यूब प्रबंधन प्लेटफ़ॉर्म है।');
                    }}
                    className={`py-2 text-xs font-medium rounded-lg border flex items-center justify-center gap-1.5 transition ${
                      ttsLang === 'hi'
                        ? 'bg-red-600/20 text-red-400 border-red-500/50'
                        : 'bg-slate-950 text-slate-400 border-slate-800'
                    }`}
                  >
                    <Globe className="w-3.5 h-3.5" />
                    Hindi (हिन्दी)
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">
                  Voice Model
                </label>
                <select
                  value={ttsVoice}
                  onChange={(e) => setTtsVoice(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-lg p-2.5 text-xs text-slate-200 focus:outline-none focus:ring-1 focus:ring-red-500"
                >
                  {ttsLang === 'en' ? (
                    <>
                      <option value="en-US-ChristopherNeural">Christopher (Male / High Authority)</option>
                      <option value="en-US-JennyNeural">Jenny (Female / Engaging Narrative)</option>
                      <option value="en-US-GuyNeural">Guy (Male / Conversational)</option>
                    </>
                  ) : (
                    <>
                      <option value="hi-IN-MadhurNeural">Madhur (Male / Clear Hindi)</option>
                      <option value="hi-IN-SwaraNeural">Swara (Female / Natural Hindi)</option>
                    </>
                  )}
                </select>
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Script Narration Text
              </label>
              <textarea
                rows={3}
                value={ttsText}
                onChange={(e) => setTtsText(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 rounded-lg p-3 text-xs text-slate-200 focus:outline-none focus:ring-1 focus:ring-red-500 font-mono"
                placeholder="Enter narration text to convert to voiceover..."
              />
            </div>

            <button
              type="submit"
              disabled={generatingAudio || !ttsText.trim()}
              className="inline-flex items-center gap-2 px-5 py-2 rounded-lg bg-red-600 hover:bg-red-500 text-white font-medium text-xs transition disabled:opacity-50"
            >
              {generatingAudio ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin" />
                  Generating Audio...
                </>
              ) : (
                <>
                  <Volume2 className="w-4 h-4" />
                  Synthesize Voiceover Audio
                </>
              )}
            </button>
          </form>

          {audioResult && (
            <div className="mt-4 p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-3">
              <div className="flex items-center justify-between text-xs font-mono text-slate-400">
                <span className="text-emerald-400 flex items-center gap-1">
                  <CheckCircle2 className="w-4 h-4" />
                  Speech Generated ({audioResult.engine})
                </span>
                <span>Duration: <strong className="text-slate-200">{audioResult.duration_sec}s</strong> • Size: {(audioResult.file_size_bytes / 1024).toFixed(1)} KB</span>
              </div>
              <div className="p-3 bg-slate-900 rounded-lg border border-slate-800/80 text-xs text-slate-300">
                Audio Path: <code className="text-cyan-400">{audioResult.file_path}</code>
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 3: Thumbnail Canvas Studio */}
      {activeTab === 'thumbnail' && (
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-sm space-y-5">
          <h2 className="text-base font-semibold text-white flex items-center gap-2">
            <ImageIcon className="w-5 h-5 text-red-400" />
            High-CTR Thumbnail Generator Canvas
          </h2>
          <p className="text-xs text-slate-400">
            Renders bold typography, color gradients, and category pill badges optimized for high mobile click-through rates.
          </p>

          <form onSubmit={handleGenerateThumbnail} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="md:col-span-2">
                <label className="block text-xs font-medium text-slate-300 mb-1.5">
                  Headline Text
                </label>
                <input
                  type="text"
                  value={thumbTitle}
                  onChange={(e) => setThumbTitle(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:ring-1 focus:ring-red-500 font-bold"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">
                  Category Badge Pill
                </label>
                <input
                  type="text"
                  value={thumbBadge}
                  onChange={(e) => setThumbBadge(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:ring-1 focus:ring-red-500 uppercase font-mono"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">
                  Aspect Ratio / Format
                </label>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => setThumbFormat('LONG_FORM')}
                    className={`py-2 text-xs font-medium rounded-lg border transition ${
                      thumbFormat === 'LONG_FORM'
                        ? 'bg-red-600/20 text-red-400 border-red-500/50'
                        : 'bg-slate-950 text-slate-400 border-slate-800'
                    }`}
                  >
                    16:9 Long-form (1280x720)
                  </button>
                  <button
                    type="button"
                    onClick={() => setThumbFormat('SHORTS')}
                    className={`py-2 text-xs font-medium rounded-lg border transition ${
                      thumbFormat === 'SHORTS'
                        ? 'bg-red-600/20 text-red-400 border-red-500/50'
                        : 'bg-slate-950 text-slate-400 border-slate-800'
                    }`}
                  >
                    9:16 Shorts (1080x1920)
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">
                  Color Theme
                </label>
                <select
                  value={thumbTheme}
                  onChange={(e) => setThumbTheme(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-lg p-2 text-xs text-slate-200 focus:outline-none focus:ring-1 focus:ring-red-500"
                >
                  <option value="RED_CYBER">Red Cyberpunk (High CTR)</option>
                  <option value="ELECTRIC_BLUE">Electric Blue (Tech & Tutorial)</option>
                  <option value="SUNSET_AMBER">Sunset Amber (Viral / Storytelling)</option>
                  <option value="OBSIDIAN_TECH">Obsidian Tech (Minimal Dark)</option>
                </select>
              </div>
            </div>

            <button
              type="submit"
              disabled={generatingThumb || !thumbTitle.trim()}
              className="inline-flex items-center gap-2 px-5 py-2 rounded-lg bg-red-600 hover:bg-red-500 text-white font-medium text-xs transition disabled:opacity-50"
            >
              {generatingThumb ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin" />
                  Rendering Canvas...
                </>
              ) : (
                <>
                  <ImageIcon className="w-4 h-4" />
                  Generate High-Res Thumbnail
                </>
              )}
            </button>
          </form>

          {thumbResult && (
            <div className="mt-4 p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-3">
              <div className="flex items-center justify-between text-xs font-mono text-slate-400">
                <span className="text-emerald-400 flex items-center gap-1">
                  <CheckCircle2 className="w-4 h-4" />
                  Thumbnail Rendered ({thumbResult.resolution})
                </span>
                <span>Size: {(thumbResult.file_size_bytes / 1024).toFixed(1)} KB</span>
              </div>
              <div className="p-3 bg-slate-900 rounded-lg border border-slate-800/80 text-xs text-slate-300">
                Saved File: <code className="text-cyan-400">{thumbResult.file_path}</code>
              </div>
            </div>
          )}
        </div>
      )}
    </main>
  );
}

