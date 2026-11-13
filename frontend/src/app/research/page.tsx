'use client';

import React, { useState, useEffect } from 'react';
import { 
  Compass, 
  Search, 
  Play, 
  RefreshCw, 
  ExternalLink, 
  CheckCircle2, 
  Clock, 
  Globe, 
  Sparkles,
  Layers,
  ArrowRight
} from 'lucide-react';
import Link from 'next/link';
import { getResearchTopics, triggerResearchPipeline } from '@/lib/api';
import { ResearchTopic } from '@/lib/types';

export default function ResearchPage() {
  const [topics, setTopics] = useState<ResearchTopic[]>([]);
  const [loading, setLoading] = useState(true);
  const [newTopic, setNewTopic] = useState('');
  const [language, setLanguage] = useState<'en' | 'hi'>('en');
  const [isAsync, setIsAsync] = useState(false);
  const [triggering, setTriggering] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const fetchTopics = async () => {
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
    fetchTopics();
  }, []);

  const handleTrigger = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTopic.trim()) return;

    try {
      setTriggering(true);
      setStatusMessage(null);
      const res = await triggerResearchPipeline({
        topic: newTopic,
        language,
        async_execution: isAsync,
      });

      setStatusMessage(
        res.pipeline_status === 'COMPLETED' || res.status === 'completed'
          ? `✓ Pipeline finished! Discovered ${res.ideas_count || 3} ideas & generated script.`
          : `✓ Pipeline submitted to background Celery queue (Task: ${res.task_id || 'active'}).`
      );
      setNewTopic('');
      await fetchTopics();
    } catch (err: any) {
      setStatusMessage(`Error: ${err.message}`);
    } finally {
      setTriggering(false);
    }
  };

  return (
    <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2.5">
            <Compass className="w-7 h-7 text-red-500" />
            YouTube Research Studio
          </h1>
          <p className="text-slate-400 text-sm mt-1">
            Autonomous market research, competitor search signals, and permitted YouTube Data API discovery.
          </p>
        </div>
        <button
          onClick={fetchTopics}
          disabled={loading}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-sm font-medium border border-slate-700 transition"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh Topics
        </button>
      </div>

      {/* Trigger Research Pipeline Card */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-sm">
        <h2 className="text-base font-semibold text-white mb-2 flex items-center gap-2">
          <Sparkles className="w-5 h-5 text-red-400" />
          Trigger 5-Agent Autonomous Research & Synthesis Pipeline
        </h2>
        <p className="text-xs text-slate-400 mb-5">
          Executes LangGraph agents: <strong>Research</strong> → <strong>Discovery</strong> → <strong>Strategy</strong> → <strong>Script Generator</strong> → <strong>Quality Review</strong>.
        </p>

        <form onSubmit={handleTrigger} className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="md:col-span-2">
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Target Topic / Keyword
              </label>
              <div className="relative">
                <Search className="w-4 h-4 text-slate-500 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={newTopic}
                  onChange={(e) => setNewTopic(e.target.value)}
                  placeholder="e.g. Next.js 15 App Router vs Django 6.0 performance"
                  className="w-full bg-slate-950 border border-slate-800 rounded-lg pl-10 pr-4 py-2.5 text-sm text-slate-200 placeholder-slate-500 focus:outline-none focus:ring-1 focus:ring-red-500"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Language Mode
              </label>
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => setLanguage('en')}
                  className={`py-2.5 text-xs font-medium rounded-lg border flex items-center justify-center gap-1.5 transition ${
                    language === 'en'
                      ? 'bg-red-600/20 text-red-400 border-red-500/50'
                      : 'bg-slate-950 text-slate-400 border-slate-800 hover:bg-slate-800'
                  }`}
                >
                  <Globe className="w-3.5 h-3.5" />
                  English
                </button>
                <button
                  type="button"
                  onClick={() => setLanguage('hi')}
                  className={`py-2.5 text-xs font-medium rounded-lg border flex items-center justify-center gap-1.5 transition ${
                    language === 'hi'
                      ? 'bg-red-600/20 text-red-400 border-red-500/50'
                      : 'bg-slate-950 text-slate-400 border-slate-800 hover:bg-slate-800'
                  }`}
                >
                  <Globe className="w-3.5 h-3.5" />
                  Hindi (हिन्दी)
                </button>
              </div>
            </div>
          </div>

          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pt-2">
            <label className="flex items-center gap-2 cursor-pointer text-xs text-slate-300">
              <input
                type="checkbox"
                checked={isAsync}
                onChange={(e) => setIsAsync(e.target.checked)}
                className="rounded border-slate-700 bg-slate-950 text-red-600 focus:ring-red-500"
              />
              <span>Dispatch as asynchronous background job (Celery + Redis)</span>
            </label>

            <button
              type="submit"
              disabled={triggering || !newTopic.trim()}
              className="inline-flex items-center justify-center gap-2 px-6 py-2.5 rounded-lg bg-red-600 hover:bg-red-500 text-white font-medium text-sm transition disabled:opacity-50"
            >
              {triggering ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin" />
                  Synthesizing Agents...
                </>
              ) : (
                <>
                  <Play className="w-4 h-4" />
                  Run Autonomous Research
                </>
              )}
            </button>
          </div>
        </form>

        {statusMessage && (
          <div className="mt-4 p-3.5 rounded-lg bg-slate-950 border border-slate-800 text-xs font-mono text-slate-300 flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
            <span>{statusMessage}</span>
          </div>
        )}
      </div>

      {/* Research History List */}
      <div className="space-y-4">
        <h3 className="text-base font-semibold text-white flex items-center gap-2">
          <Layers className="w-5 h-5 text-slate-400" />
          Active Research Investigations ({topics.length})
        </h3>

        {loading ? (
          <div className="py-12 text-center text-slate-500 text-sm">
            <RefreshCw className="w-6 h-6 animate-spin mx-auto mb-2 text-slate-400" />
            Loading research topics...
          </div>
        ) : topics.length === 0 ? (
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-8 text-center text-slate-400">
            <Compass className="w-10 h-10 mx-auto mb-3 text-slate-600" />
            <p className="text-sm">No research topics recorded yet.</p>
            <p className="text-xs text-slate-500 mt-1">Enter a keyword above to trigger the 5-agent LangGraph workflow.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4">
            {topics.map((t) => (
              <div key={t.id} className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm space-y-4">
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-2 border-b border-slate-800/80 pb-3">
                  <div>
                    <div className="flex items-center gap-2.5">
                      <h4 className="text-base font-semibold text-white">{t.title}</h4>
                      <span className="text-[11px] font-mono uppercase px-2 py-0.5 rounded bg-slate-800 text-slate-300">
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
                    <p className="text-xs text-slate-400 mt-1 flex items-center gap-3">
                      <span>Org: <strong className="text-slate-300">{t.organization_name || 'Default Studio'}</strong></span>
                      <span>Relevance: <strong className="text-emerald-400">{(t.relevance_score * 100).toFixed(0)}%</strong></span>
                      <span>Discovered: {new Date(t.created_at).toLocaleDateString()}</span>
                    </p>
                  </div>

                  <div className="flex items-center gap-2">
                    <Link
                      href="/topics"
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-medium text-slate-200 transition"
                    >
                      <span>View Ideas ({t.ideas?.length || 0})</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </Link>
                  </div>
                </div>

                {/* Sources Attribution */}
                {t.sources && t.sources.length > 0 && (
                  <div>
                    <h5 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                      Permitted Data Sources & Competitor Channels ({t.sources.length})
                    </h5>
                    <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2.5">
                      {t.sources.map((src) => (
                        <div key={src.id} className="bg-slate-950 border border-slate-800/80 rounded-lg p-3 text-xs">
                          <div className="font-medium text-slate-200 truncate">{src.title}</div>
                          <div className="text-slate-400 mt-1 flex items-center justify-between">
                            <span>{src.channel_title}</span>
                            <span className="font-mono text-cyan-400">{src.view_count.toLocaleString()} views</span>
                          </div>
                          {src.url && (
                            <a 
                              href={src.url} 
                              target="_blank" 
                              rel="noreferrer" 
                              className="mt-2 text-[11px] text-red-400 hover:text-red-300 flex items-center gap-1 truncate"
                            >
                              <ExternalLink className="w-3 h-3 shrink-0" />
                              <span className="truncate">{src.url}</span>
                            </a>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </main>
  );
}
