'use client';

import React, { useState, useEffect } from 'react';
import { 
  History, 
  CheckCircle2, 
  Activity, 
  Cpu, 
  Zap, 
  RefreshCw, 
  Layers, 
  Clock, 
  ShieldCheck,
  BrainCircuit,
  AlertCircle
} from 'lucide-react';
import { getResearchTopics } from '@/lib/api';
import { ResearchTopic } from '@/lib/types';

export default function HistoryPage() {
  const [topics, setTopics] = useState<ResearchTopic[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchHistory = async () => {
    try {
      setLoading(true);
      const data = await getResearchTopics();
      setTopics(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchHistory();
  }, []);

  const agents = [
    { name: 'Research Agent', role: 'Collects permitted competitor & YouTube metadata heuristics.', icon: BrainCircuit, color: 'text-cyan-400' },
    { name: 'Topic Discovery Agent', role: 'Synthesizes high-CTR angles, hooks & audience profiles.', icon: Zap, color: 'text-amber-400' },
    { name: 'Strategy Agent', role: 'Determines duration, pacing & Shorts vs Long-form blueprint.', icon: Activity, color: 'text-purple-400' },
    { name: 'Script Generation Agent', role: 'Drafts bilingual scene-by-scene visual & audio script breakdown.', icon: Cpu, color: 'text-emerald-400' },
    { name: 'Quality Review Agent', role: 'Audits retention, integrity & locks content for Human Approval.', icon: ShieldCheck, color: 'text-red-400' },
  ];

  return (
    <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2.5">
            <History className="w-7 h-7 text-red-500" />
            Autonomous Agent History & Execution Traces
          </h1>
          <p className="text-slate-400 text-sm mt-1">
            Complete audit trail of the 5-Agent LangGraph pipeline executions, token usage, and tenant safety locks.
          </p>
        </div>
        <button
          onClick={fetchHistory}
          disabled={loading}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-sm font-medium border border-slate-700 transition"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh Traces
        </button>
      </div>

      {/* 5-Agent Architecture Diagram */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-sm">
        <h2 className="text-sm font-semibold text-white uppercase tracking-wider mb-4 flex items-center gap-2">
          <Layers className="w-4 h-4 text-red-400" />
          LangGraph 5-Agent Orchestration Blueprint
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          {agents.map((agent, i) => {
            const Icon = agent.icon;
            return (
              <div 
                key={agent.name}
                className="bg-slate-950 border border-slate-800 rounded-lg p-3.5 flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-[10px] font-mono text-slate-500 font-bold">0{i + 1}</span>
                    <Icon className={`w-4 h-4 ${agent.color}`} />
                  </div>
                  <h3 className="text-xs font-semibold text-white">{agent.name}</h3>
                  <p className="text-[11px] text-slate-400 mt-1 leading-snug">
                    {agent.role}
                  </p>
                </div>
                <div className="mt-3 pt-2 border-t border-slate-800/80 flex items-center gap-1.5 text-[10px] text-emerald-400">
                  <CheckCircle2 className="w-3 h-3" />
                  <span>State Verified</span>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Execution Traces */}
      <div className="space-y-4">
        <h3 className="text-base font-semibold text-white flex items-center gap-2">
          <Clock className="w-4 h-4 text-slate-400" />
          Recent Pipeline Executions ({topics.length})
        </h3>

        {loading ? (
          <div className="py-12 text-center text-slate-500 text-sm">
            <RefreshCw className="w-6 h-6 animate-spin mx-auto mb-2 text-slate-400" />
            Loading agent execution history...
          </div>
        ) : topics.length === 0 ? (
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-8 text-center text-slate-400">
            <History className="w-10 h-10 mx-auto mb-3 text-slate-600" />
            <p className="text-sm">No agent execution history recorded yet.</p>
          </div>
        ) : (
          <div className="space-y-3">
            {topics.map((t) => (
              <div 
                key={t.id}
                className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm space-y-3"
              >
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-2 border-b border-slate-800/80 pb-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h4 className="text-sm font-semibold text-white">{t.title}</h4>
                      <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                        {t.target_language.toUpperCase()}
                      </span>
                      <span className={`text-[10px] font-bold uppercase px-2 py-0.5 rounded ${
                        t.status === 'COMPLETED'
                          ? 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30'
                          : 'bg-amber-500/15 text-amber-400 border border-amber-500/30'
                      }`}>
                        {t.status}
                      </span>
                    </div>
                    <div className="text-xs text-slate-400 mt-1 flex items-center gap-4">
                      <span>Workspace: <strong className="text-slate-300">{t.organization_name || 'Default Studio'}</strong></span>
                      <span>Relevance: <strong className="text-emerald-400">{(t.relevance_score * 100).toFixed(0)}%</strong></span>
                      <span>Discovered: {new Date(t.created_at).toLocaleString()}</span>
                    </div>
                  </div>

                  <div className="flex items-center gap-3 text-xs font-mono text-slate-400">
                    <span className="bg-slate-950 px-2.5 py-1 rounded border border-slate-800">
                      Ideas: <strong className="text-cyan-400">{t.ideas?.length || 0}</strong>
                    </span>
                    <span className="bg-slate-950 px-2.5 py-1 rounded border border-slate-800">
                      Sources: <strong className="text-amber-400">{t.sources?.length || 0}</strong>
                    </span>
                  </div>
                </div>

                {/* Pipeline Steps Sequence */}
                <div className="flex items-center gap-2 overflow-x-auto py-1 text-xs">
                  <span className="text-[11px] text-slate-500 font-mono shrink-0">Workflow Trail:</span>
                  <div className="flex items-center gap-1.5 shrink-0">
                    <span className="px-2 py-0.5 rounded bg-cyan-950/60 border border-cyan-800/40 text-cyan-300 font-mono text-[10px]">
                      1. Research (YouTube API)
                    </span>
                    <span className="text-slate-600">→</span>
                    <span className="px-2 py-0.5 rounded bg-amber-950/60 border border-amber-800/40 text-amber-300 font-mono text-[10px]">
                      2. Topic Discovery
                    </span>
                    <span className="text-slate-600">→</span>
                    <span className="px-2 py-0.5 rounded bg-purple-950/60 border border-purple-800/40 text-purple-300 font-mono text-[10px]">
                      3. Strategy
                    </span>
                    <span className="text-slate-600">→</span>
                    <span className="px-2 py-0.5 rounded bg-emerald-950/60 border border-emerald-800/40 text-emerald-300 font-mono text-[10px]">
                      4. Script Generator
                    </span>
                    <span className="text-slate-600">→</span>
                    <span className="px-2 py-0.5 rounded bg-red-950/60 border border-red-800/40 text-red-300 font-mono text-[10px]">
                      5. Human Review Gate
                    </span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </main>
  );
}
