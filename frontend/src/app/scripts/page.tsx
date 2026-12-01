'use client';

import React, { useState, useEffect } from 'react';
import { 
  ScrollText, 
  Video, 
  Globe, 
  ShieldCheck, 
  Clock, 
  RefreshCw, 
  CheckCircle2, 
  AlertCircle, 
  FileText,
  Volume2,
  Eye,
  Film,
  Sparkles,
  AlertTriangle,
  BookOpen,
  Music,
  Mic,
  Layers
} from 'lucide-react';
import { getScriptVersions, getVideoDrafts, triggerResearchPipeline } from '@/lib/api';
import { ScriptVersion, VideoDraft } from '@/lib/types';

const STATUS_BADGE_MAP: Record<string, string> = {
  GENERATING: 'bg-blue-500/15 text-blue-300 border-blue-500/30',
  QUALITY_FAILED: 'bg-red-500/20 text-red-300 border-red-500/40',
  NEEDS_REVISION: 'bg-amber-500/20 text-amber-300 border-amber-500/40',
  PENDING_APPROVAL: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  APPROVED: 'bg-emerald-600/25 text-emerald-200 border-emerald-500/50',
  RENDERING: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30',
  READY_FOR_PREVIEW: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30',
  REJECTED: 'bg-rose-900/40 text-rose-300 border-rose-500/40',
};

const BREAKDOWN_LABELS: Record<string, { label: string; max: number }> = {
  topic_relevance: { label: 'Topic Relevance', max: 15 },
  factual_support: { label: 'Factual Support & Claim Safety', max: 20 },
  content_depth: { label: 'Content Depth & Information', max: 20 },
  language_fluency: { label: 'Language Fluency', max: 15 },
  structure_storytelling: { label: 'Structure & Storytelling', max: 10 },
  repetition_originality: { label: 'Repetition & Originality', max: 10 },
  voice_visual_readiness: { label: 'Voice & Visual Readiness', max: 10 },
};

export default function ScriptsPage() {
  const [scripts, setScripts] = useState<ScriptVersion[]>([]);
  const [drafts, setDrafts] = useState<VideoDraft[]>([]);
  const [loading, setLoading] = useState(true);
  const [regenerating, setRegenerating] = useState(false);
  const [selectedScriptId, setSelectedScriptId] = useState<string | null>(null);

  const fetchData = async () => {
    try {
      setLoading(true);
      const [scriptData, draftData] = await Promise.all([
        getScriptVersions(),
        getVideoDrafts()
      ]);
      setScripts(scriptData);
      setDrafts(draftData);
      if (scriptData.length > 0 && !selectedScriptId) {
        setSelectedScriptId(scriptData[0].id);
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const activeScript = scripts.find(s => s.id === selectedScriptId) || scripts[0];
  const relatedDraft = activeScript ? drafts.find(d => d.id === activeScript.draft) : null;
  const activeStatus = activeScript?.draft_status || activeScript?.quality_status || relatedDraft?.status || 'PENDING_APPROVAL';

  const handleRegenerateRevision = async () => {
    if (!activeScript) return;
    try {
      setRegenerating(true);
      await triggerResearchPipeline({
        topic: activeScript.title || activeScript.draft_title || 'Research Topic',
        language: activeScript.language,
        async_execution: true,
        parent_draft_id: activeScript.draft,
      });
      alert('New revision queued asynchronously without overwriting the previous version. Refresh shortly to inspect.');
      await fetchData();
    } catch (err: any) {
      alert(`Failed to queue revision: ${err.message}`);
    } finally {
      setRegenerating(false);
    }
  };

  return (
    <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2.5">
            <ScrollText className="w-7 h-7 text-red-500" />
            Script Studio & Content Quality Inspector
          </h1>
          <p className="text-slate-400 text-sm mt-1">
            Structured content points, factual source provenance, 100-point quality scoring, voice/visual readiness, and human approval guardrails.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          {activeScript && (
            <button
              onClick={handleRegenerateRevision}
              disabled={regenerating}
              className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-red-600/20 hover:bg-red-600/30 text-red-300 text-sm font-medium border border-red-500/40 transition"
            >
              <Sparkles className={`w-4 h-4 ${regenerating ? 'animate-spin' : ''}`} />
              {regenerating ? 'Queuing Revision...' : 'Regenerate Revision'}
            </button>
          )}
          <button
            onClick={fetchData}
            disabled={loading}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-sm font-medium border border-slate-700 transition"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh Scripts
          </button>
        </div>
      </div>

      {loading ? (
        <div className="py-16 text-center text-slate-500 text-sm">
          <RefreshCw className="w-6 h-6 animate-spin mx-auto mb-2 text-slate-400" />
          Loading scripts, quality breakdown, and production cues...
        </div>
      ) : scripts.length === 0 ? (
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-10 text-center text-slate-400">
          <Film className="w-10 h-10 mx-auto mb-3 text-slate-600" />
          <p className="text-sm font-medium">No structured script versions generated yet.</p>
          <p className="text-xs text-slate-500 mt-1">
            Trigger the 5-Agent Research Pipeline in Research Studio to synthesize a complete script version.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
          {/* Script Version Selector Sidebar */}
          <div className="lg:col-span-1 space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
              Script Versions ({scripts.length})
            </h3>
            <div className="space-y-2">
              {scripts.map((s) => {
                const isSelected = s.id === activeScript?.id;
                const sStatus = s.draft_status || s.quality_status || 'PENDING_APPROVAL';
                return (
                  <button
                    key={s.id}
                    onClick={() => setSelectedScriptId(s.id)}
                    className={`w-full text-left p-3.5 rounded-xl border transition flex flex-col gap-1.5 ${
                      isSelected
                        ? 'bg-red-600/15 border-red-500/40 text-white'
                        : 'bg-slate-900 border-slate-800 text-slate-400 hover:text-slate-200 hover:border-slate-700'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-1">
                      <span className="font-semibold text-xs text-white truncate">
                        v{s.version_number} • {s.format}
                      </span>
                      <span className="text-[10px] uppercase font-mono px-1.5 py-0.5 rounded bg-slate-800 text-slate-300 shrink-0">
                        {s.language.toUpperCase()}
                      </span>
                    </div>
                    <p className="text-xs text-slate-200 font-medium line-clamp-2">
                      {s.title || s.draft_title || s.hook}
                    </p>
                    <div className="flex items-center justify-between mt-1">
                      <span className={`text-[10px] font-mono px-1.5 py-0.5 rounded border ${STATUS_BADGE_MAP[sStatus] || 'bg-slate-800 text-slate-300 border-slate-700'}`}>
                        {sStatus}
                      </span>
                      <span className="text-[11px] font-mono text-emerald-400 font-bold">
                        {Math.round(s.quality_score || 0)}/100
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Active Script Inspector */}
          {activeScript && (
            <div className="lg:col-span-3 space-y-6">
              {/* Top Metadata & Status Card */}
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3 border-b border-slate-800 pb-4">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-lg font-bold text-white">
                        {activeScript.title || activeScript.draft_title || `Script Version ${activeScript.version_number}`}
                      </span>
                    </div>
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <span className={`px-2 py-0.5 rounded font-mono font-semibold border ${STATUS_BADGE_MAP[activeStatus] || 'bg-slate-800 text-slate-300 border-slate-700'}`}>
                        {activeStatus}
                      </span>
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-red-600/20 text-red-300 border border-red-500/30">
                        <Globe className="w-3 h-3" />
                        {activeScript.language === 'hi' ? 'Hindi (हिन्दी)' : 'English'}
                      </span>
                      <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300 font-mono">
                        {activeScript.format}
                      </span>
                      <span className="px-2 py-0.5 rounded bg-slate-800 text-cyan-300 font-mono">
                        ⏱ ~{activeScript.estimated_duration_sec || 45}s ({activeScript.word_count || 0} words)
                      </span>
                      {activeScript.provenance && (
                        <span className="px-2 py-0.5 rounded bg-slate-950 border border-slate-700 text-slate-400 font-mono">
                          Source: {activeScript.provenance}
                        </span>
                      )}
                    </div>
                    {activeScript.parent_draft && (
                      <p className="text-[11px] font-mono text-cyan-400">
                        ↳ Replacement revision linked to parent draft: {activeScript.parent_draft}
                      </p>
                    )}
                    {activeScript.generation_metadata && Object.keys(activeScript.generation_metadata).length > 0 && (
                      <div className="mt-2 p-2.5 rounded-lg bg-slate-950/70 border border-slate-800/80 text-[11px] font-mono text-slate-300 space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-slate-400">Pipeline:</span>
                          <span className="text-emerald-300">{activeScript.generation_metadata.pipeline_provenance || activeScript.provenance}</span>
                          {activeScript.generation_metadata.script_provider && (
                            <>
                              <span className="text-slate-600">|</span>
                              <span className="text-slate-400">Script Agent:</span>
                              <span className="text-cyan-300">{activeScript.generation_metadata.script_provider}</span>
                            </>
                          )}
                          {activeScript.generation_metadata.grounding_mode && (
                            <>
                              <span className="text-slate-600">|</span>
                              <span className="text-slate-400">Grounding:</span>
                              <span className="text-amber-300">{activeScript.generation_metadata.grounding_mode}</span>
                            </>
                          )}
                          {activeScript.generation_metadata.speech_rate_wps && (
                            <>
                              <span className="text-slate-600">|</span>
                              <span className="text-slate-400">Rate: {activeScript.generation_metadata.speech_rate_wps} wps</span>
                            </>
                          )}
                        </div>
                        {activeScript.generation_metadata.agent_providers && Object.keys(activeScript.generation_metadata.agent_providers).length > 0 && (
                          <div className="flex flex-wrap gap-1.5 pt-0.5">
                            {Object.entries(activeScript.generation_metadata.agent_providers).map(([agent, prov]) => (
                              <span key={agent} className="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-800 text-[10px] text-slate-300">
                                {agent.replace('_agent', '')}: {prov}
                              </span>
                            ))}
                          </div>
                        )}
                        {activeScript.generation_metadata.fallback_reason && (
                          <p className="text-[10px] text-amber-400/90 truncate" title={activeScript.generation_metadata.fallback_reason}>
                            Fallback reason: {activeScript.generation_metadata.fallback_reason}
                          </p>
                        )}
                      </div>
                    )}
                  </div>

                  {/* Safety Badge */}
                  <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-xs font-semibold shrink-0">
                    <ShieldCheck className="w-4 h-4 shrink-0" />
                    <span>Human Approval Required</span>
                  </div>
                </div>

                {/* Quality Score & 7-Dimension Breakdown */}
                <div className="bg-slate-950 border border-slate-800 rounded-lg p-4 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold uppercase tracking-wider text-slate-300">
                      Deterministic Quality Gate Score
                    </span>
                    <span className={`text-sm font-mono font-bold ${
                      (activeScript.quality_score || 0) >= 75 ? 'text-emerald-400' : 'text-red-400'
                    }`}>
                      {Math.round(activeScript.quality_score || 0)} / 100
                    </span>
                  </div>
                  {activeScript.quality_breakdown && Object.keys(activeScript.quality_breakdown).length > 0 && (
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5 text-xs">
                      {Object.entries(activeScript.quality_breakdown).map(([key, val]) => {
                        const meta = BREAKDOWN_LABELS[key] || { label: key, max: 20 };
                        const pct = Math.min(100, Math.round((Number(val) / meta.max) * 100));
                        return (
                          <div key={key} className="bg-slate-900 border border-slate-800/80 rounded p-2 space-y-1">
                            <div className="flex justify-between text-[11px]">
                              <span className="text-slate-300 truncate">{meta.label}</span>
                              <span className="font-mono text-slate-200">{val}/{meta.max}</span>
                            </div>
                            <div className="w-full h-1.5 bg-slate-800 rounded-full overflow-hidden">
                              <div
                                className={`h-full ${pct >= 75 ? 'bg-emerald-500' : pct >= 50 ? 'bg-amber-500' : 'bg-red-500'}`}
                                style={{ width: `${pct}%` }}
                              />
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}

                  {/* Detected Issues */}
                  {activeScript.detected_issues && activeScript.detected_issues.length > 0 && (
                    <div className="bg-red-950/30 border border-red-500/30 rounded p-3 text-xs space-y-1">
                      <div className="font-semibold text-red-300 flex items-center gap-1.5">
                        <AlertTriangle className="w-3.5 h-3.5" />
                        Detected Quality Issues ({activeScript.defect_flags?.join(', ')})
                      </div>
                      <ul className="list-disc list-inside text-red-200/90 space-y-0.5">
                        {activeScript.detected_issues.map((iss, idx) => (
                          <li key={idx}>{iss}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>

                {/* Hook & Storyline */}
                <div className="bg-slate-950 border border-slate-800/80 rounded-lg p-4">
                  <div className="text-xs font-semibold uppercase tracking-wider text-red-400 mb-1 flex items-center gap-1.5">
                    <AlertCircle className="w-3.5 h-3.5" />
                    Opening Hook
                  </div>
                  <p className="text-sm text-slate-200 font-medium leading-relaxed italic">
                    &ldquo;{activeScript.hook}&rdquo;
                  </p>
                </div>

                <div className="text-xs text-slate-300 leading-relaxed">
                  <strong className="text-slate-400 block mb-1 uppercase tracking-wider text-[11px]">Core Storyline:</strong>
                  {activeScript.storyline}
                </div>
              </div>

              {/* Individual Content Points & Claim Attribution */}
              {activeScript.content_points && activeScript.content_points.length > 0 && (
                <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm space-y-4">
                  <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                    <Layers className="w-4 h-4 text-amber-400" />
                    Structured Content Points & Claim Attribution ({activeScript.content_points.length})
                  </h3>
                  <div className="space-y-2.5">
                    {activeScript.content_points.map((pt, idx) => (
                      <div key={idx} className="bg-slate-950 border border-slate-800 rounded-lg p-3.5 space-y-1.5">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="text-xs font-bold text-white">
                            {pt.point_number || idx + 1}. {pt.heading}
                          </span>
                          <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-amber-500/10 text-amber-300 border border-amber-500/20">
                            {pt.claim_type}
                          </span>
                        </div>
                        <p className="text-xs text-slate-300 leading-relaxed">{pt.explanation}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Sources & Factual Support */}
              {activeScript.sources_notes && (
                <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                      <BookOpen className="w-4 h-4 text-cyan-400" />
                      Research Sources & Factual Notes
                    </h3>
                    <span className={`text-[11px] font-mono px-2 py-0.5 rounded border ${
                      activeScript.sources_notes.is_verified_research
                        ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30'
                        : 'bg-amber-500/10 text-amber-300 border-amber-500/30'
                    }`}>
                      {activeScript.sources_notes.is_verified_research ? 'Verified Public Sources' : 'Contains Unverified / Offline References'}
                    </span>
                  </div>
                  {activeScript.sources_notes.unverified_warnings && activeScript.sources_notes.unverified_warnings.length > 0 && (
                    <div className="bg-amber-950/30 border border-amber-500/30 rounded p-2.5 text-xs text-amber-200 space-y-1">
                      {activeScript.sources_notes.unverified_warnings.map((w, i) => (
                        <div key={i}>⚠ {w}</div>
                      ))}
                    </div>
                  )}
                  {activeScript.sources_notes.sources && activeScript.sources_notes.sources.length > 0 && (
                    <div className="space-y-2">
                      {activeScript.sources_notes.sources.map((src, idx) => (
                        <div key={idx} className="bg-slate-950 border border-slate-800 rounded p-3 text-xs space-y-1">
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold text-slate-200">{src.title}</span>
                            <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">
                              {src.source_type}
                            </span>
                          </div>
                          {src.url && (
                            <div className="text-[11px] font-mono text-cyan-400 truncate">{src.url}</div>
                          )}
                          {src.retrieval_date && (
                            <div className="text-[10px] text-slate-500">Retrieved: {new Date(src.retrieval_date).toLocaleString()}</div>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* Voice & Visual Readiness Diagnostics */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
                  <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                    <Mic className="w-4 h-4 text-emerald-400" />
                    Voice Readiness
                  </h3>
                  <div className="text-xs space-y-1.5 text-slate-300">
                    <div>Status: <span className={activeScript.voice_readiness?.ready ? 'text-emerald-400 font-semibold' : 'text-amber-400'}>{activeScript.voice_readiness?.ready ? 'TTS Ready (Clean Narration)' : 'Needs Check'}</span></div>
                    <div>Music Mood: <span className="text-slate-200 flex items-center gap-1 inline-flex"><Music className="w-3 h-3 text-cyan-400" /> {activeScript.music_mood || 'Ambient background'}</span></div>
                    {activeScript.pronunciation_notes && activeScript.pronunciation_notes.length > 0 && (
                      <div className="pt-1">
                        <span className="text-slate-400 block mb-1">Pronunciation Notes:</span>
                        <ul className="list-disc list-inside text-[11px] text-slate-300 space-y-0.5">
                          {activeScript.pronunciation_notes.map((n, i) => <li key={i}>{n}</li>)}
                        </ul>
                      </div>
                    )}
                  </div>
                </div>

                <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
                  <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                    <Eye className="w-4 h-4 text-cyan-400" />
                    Visual Readiness
                  </h3>
                  <div className="text-xs space-y-1.5 text-slate-300">
                    <div>Status: <span className={activeScript.visual_readiness?.ready ? 'text-emerald-400 font-semibold' : 'text-amber-400'}>{activeScript.visual_readiness?.ready ? 'Storyboard Cards Ready' : 'Incomplete Visual Cues'}</span></div>
                    <div>Renderer Mode: <span className="font-mono text-cyan-300">{activeScript.visual_readiness?.renderer_mode || 'STATIC_STORYBOARD_SLIDESHOW'}</span></div>
                    <div className="text-[11px] text-slate-400">
                      Generates static scene cards synced with voiceover duration (not animated motion video).
                    </div>
                  </div>
                </div>
              </div>

              {/* Scene Breakdown Table */}
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                    <Video className="w-4 h-4 text-red-400" />
                    Scene-by-Scene Production Breakdown
                  </h3>
                  <span className="text-xs text-slate-400 font-mono">
                    Total Scenes: {activeScript.scene_breakdown?.length || 0}
                  </span>
                </div>

                <div className="space-y-3">
                  {activeScript.scene_breakdown?.map((scene, idx) => (
                    <div 
                      key={idx}
                      className="bg-slate-950 border border-slate-800/80 rounded-lg p-4 space-y-3"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs border-b border-slate-900 pb-2">
                        <span className="font-bold text-red-400 font-mono">
                          SCENE {scene.scene_number || idx + 1} • {scene.transition || 'CUT'}
                        </span>
                        <div className="flex items-center gap-3 text-slate-400 font-mono">
                          {scene.sfx_suggestion && <span className="text-[11px]">SFX: {scene.sfx_suggestion}</span>}
                          <span className="flex items-center gap-1">
                            <Clock className="w-3 h-3" />
                            {scene.duration_sec || 5}s
                          </span>
                        </div>
                      </div>

                      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                        <div className="space-y-1">
                          <div className="text-slate-400 font-medium flex items-center gap-1.5 text-[11px]">
                            <Eye className="w-3 h-3 text-cyan-400" />
                            Visual Description & Prompt
                          </div>
                          <p className="text-slate-200 bg-slate-900/60 p-2.5 rounded border border-slate-800/50 leading-relaxed">
                            {scene.visual_cue}
                          </p>
                          {scene.visual_generation_prompt && (
                            <p className="text-[11px] text-slate-400 italic px-1">
                              Image Prompt: {scene.visual_generation_prompt}
                            </p>
                          )}
                        </div>

                        <div className="space-y-1">
                          <div className="text-slate-400 font-medium flex items-center gap-1.5 text-[11px]">
                            <Volume2 className="w-3 h-3 text-emerald-400" />
                            Clean Voiceover Narration
                          </div>
                          <p className="text-slate-200 bg-slate-900/60 p-2.5 rounded border border-slate-800/50 leading-relaxed">
                            {scene.audio_narration}
                          </p>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Call to Action Box */}
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm space-y-2">
                <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Call to Action (CTA) & Outro
                </div>
                <p className="text-sm text-slate-200 italic bg-slate-950 p-3 rounded-lg border border-slate-800">
                  &ldquo;{activeScript.call_to_action}&rdquo;
                </p>
              </div>

              {/* Full Script Text */}
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm space-y-2">
                <div className="text-xs font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-2">
                  <FileText className="w-4 h-4 text-slate-400" />
                  Complete Spoken Teleprompter Script
                </div>
                <div className="bg-slate-950 border border-slate-800 rounded-lg p-4 font-mono text-xs text-slate-300 whitespace-pre-wrap leading-relaxed max-h-80 overflow-y-auto">
                  {activeScript.full_script_text}
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </main>
  );
}
