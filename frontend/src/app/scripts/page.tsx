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
  Film
} from 'lucide-react';
import { getScriptVersions, getVideoDrafts } from '@/lib/api';
import { ScriptVersion, VideoDraft } from '@/lib/types';

export default function ScriptsPage() {
  const [scripts, setScripts] = useState<ScriptVersion[]>([]);
  const [drafts, setDrafts] = useState<VideoDraft[]>([]);
  const [loading, setLoading] = useState(true);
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

  return (
    <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2.5">
            <ScrollText className="w-7 h-7 text-red-500" />
            Script Studio & Scene Breakdown
          </h1>
          <p className="text-slate-400 text-sm mt-1">
            Scene-by-scene visual cues, dual Hindi/English narration, and human review locking.
          </p>
        </div>
        <button
          onClick={fetchData}
          disabled={loading}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-sm font-medium border border-slate-700 transition"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh Scripts
        </button>
      </div>

      {loading ? (
        <div className="py-16 text-center text-slate-500 text-sm">
          <RefreshCw className="w-6 h-6 animate-spin mx-auto mb-2 text-slate-400" />
          Loading scripts and scene cues...
        </div>
      ) : scripts.length === 0 ? (
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-10 text-center text-slate-400">
          <Film className="w-10 h-10 mx-auto mb-3 text-slate-600" />
          <p className="text-sm font-medium">No scripts generated yet.</p>
          <p className="text-xs text-slate-500 mt-1">
            Trigger the 5-Agent Research Pipeline in Research Studio to automatically synthesize a script.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
          {/* Script Version Selector Sidebar */}
          <div className="lg:col-span-1 space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
              Available Scripts ({scripts.length})
            </h3>
            <div className="space-y-2">
              {scripts.map((s) => {
                const isSelected = s.id === (activeScript?.id);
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
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-xs text-white">v{s.version_number} • {s.format}</span>
                      <span className="text-[10px] uppercase font-mono px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">
                        {s.language.toUpperCase()}
                      </span>
                    </div>
                    <p className="text-xs text-slate-300 line-clamp-2">
                      {s.hook}
                    </p>
                    <span className="text-[10px] text-slate-500 font-mono mt-1">
                      {s.scene_breakdown?.length || 0} Scenes • {new Date(s.created_at).toLocaleDateString()}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Active Script Inspector */}
          {activeScript && (
            <div className="lg:col-span-3 space-y-6">
              {/* Header Box */}
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-800 pb-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-lg font-bold text-white">
                        Script Version {activeScript.version_number}
                      </span>
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-red-600/20 text-red-400 border border-red-500/30">
                        <Globe className="w-3 h-3" />
                        {activeScript.language === 'hi' ? 'Hindi (हिन्दी)' : 'English'}
                      </span>
                      <span className="px-2 py-0.5 rounded text-xs font-medium bg-slate-800 text-slate-300 font-mono">
                        {activeScript.format}
                      </span>
                    </div>
                    <p className="text-xs text-slate-400 mt-1">
                      Created on {new Date(activeScript.created_at).toLocaleString()}
                    </p>
                  </div>

                  {/* Safety Status */}
                  <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-xs font-semibold">
                    <ShieldCheck className="w-4 h-4 shrink-0" />
                    <span>Human Approval Enforced</span>
                  </div>
                </div>

                {/* Hook Box */}
                <div className="bg-slate-950 border border-slate-800/80 rounded-lg p-4">
                  <div className="text-xs font-semibold uppercase tracking-wider text-red-400 mb-1 flex items-center gap-1.5">
                    <AlertCircle className="w-3.5 h-3.5" />
                    Opening Hook (Visual & Verbal Retention Trigger)
                  </div>
                  <p className="text-sm text-slate-200 font-medium leading-relaxed italic">
                    &ldquo;{activeScript.hook}&rdquo;
                  </p>
                </div>

                {/* Storyline Overview */}
                <div className="text-xs text-slate-300 leading-relaxed">
                  <strong className="text-slate-400 block mb-1 uppercase tracking-wider text-[11px]">Core Storyline & Thesis:</strong>
                  {activeScript.storyline}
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
                  {activeScript.scene_breakdown?.map((scene: any, idx: number) => (
                    <div 
                      key={idx}
                      className="bg-slate-950 border border-slate-800/80 rounded-lg p-4 space-y-3"
                    >
                      <div className="flex items-center justify-between text-xs border-b border-slate-900 pb-2">
                        <span className="font-bold text-red-400 font-mono">
                          SCENE {scene.scene_number || idx + 1}
                        </span>
                        <span className="flex items-center gap-1 text-slate-400 font-mono">
                          <Clock className="w-3 h-3" />
                          {scene.duration_sec || 5}s
                        </span>
                      </div>

                      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                        {/* Visual Cue */}
                        <div className="space-y-1">
                          <div className="text-slate-400 font-medium flex items-center gap-1.5 text-[11px]">
                            <Eye className="w-3 h-3 text-cyan-400" />
                            Visual Cue (B-Roll / Animation / Camera)
                          </div>
                          <p className="text-slate-200 bg-slate-900/60 p-2.5 rounded border border-slate-800/50 leading-relaxed">
                            {scene.visual_cue}
                          </p>
                        </div>

                        {/* Audio Narration */}
                        <div className="space-y-1">
                          <div className="text-slate-400 font-medium flex items-center gap-1.5 text-[11px]">
                            <Volume2 className="w-3 h-3 text-emerald-400" />
                            Voiceover / Narration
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
                  Full Raw Teleprompter Script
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
