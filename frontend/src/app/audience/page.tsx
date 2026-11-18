'use client';

import React, { useState, useEffect } from 'react';
import { 
  Users, BarChart2, TrendingUp, HelpCircle, Lightbulb, 
  RefreshCw, CheckCircle, ArrowRight, ShieldCheck, Tag
} from 'lucide-react';
import { 
  getAudienceDashboard, runAudienceAnalysis, convertDemandSignalToTopic, 
  getChannels 
} from '@/lib/api';
import { AudienceDashboardSummary, YouTubeChannel } from '@/lib/types';

export default function AudiencePage() {
  const [channels, setChannels] = useState<YouTubeChannel[]>([]);
  const [selectedChannel, setSelectedChannel] = useState<string>('');
  const [days, setDays] = useState<number>(28);
  const [summary, setSummary] = useState<AudienceDashboardSummary | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [analyzing, setAnalyzing] = useState<boolean>(false);
  const [convertingId, setConvertingId] = useState<string | null>(null);

  useEffect(() => {
    loadChannels();
  }, []);

  useEffect(() => {
    if (selectedChannel) {
      loadAudienceData(selectedChannel, days);
    }
  }, [selectedChannel, days]);

  async function loadChannels() {
    try {
      const data = await getChannels();
      setChannels(data);
      if (data.length > 0) {
        setSelectedChannel(data[0].id);
      } else {
        setLoading(false);
      }
    } catch {
      setLoading(false);
    }
  }

  async function loadAudienceData(channelId: string, timeframe: number) {
    setLoading(true);
    try {
      const data = await getAudienceDashboard(channelId, timeframe);
      setSummary(data);
    } finally {
      setLoading(false);
    }
  }

  async function handleRunAnalysis() {
    if (!selectedChannel) return;
    setAnalyzing(true);
    try {
      await runAudienceAnalysis(selectedChannel);
      loadAudienceData(selectedChannel, days);
    } catch (err: any) {
      alert(`Analysis failed: ${err.message}`);
    } finally {
      setAnalyzing(false);
    }
  }

  async function handleConvertTopic(signalId: string) {
    setConvertingId(signalId);
    try {
      const res = await convertDemandSignalToTopic(signalId);
      alert(`Promoted to Research Topic: "${res.topic_title}". Navigate to Topic Discovery to inspect.`);
      loadAudienceData(selectedChannel, days);
    } catch (err: any) {
      alert(`Failed to convert topic: ${err.message}`);
    } finally {
      setConvertingId(null);
    }
  }

  return (
    <div className="p-8 max-w-7xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-6">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <Users className="w-6 h-6 text-indigo-400" />
            Audience Intelligence & Content Demand Studio
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Data-driven audience sentiment, recurring FAQ clustering, and high-demand topic discovery.
          </p>
        </div>

        {/* Channel & Controls */}
        <div className="flex items-center gap-3">
          <select 
            value={selectedChannel} 
            onChange={(e) => setSelectedChannel(e.target.value)}
            className="bg-slate-900 border border-slate-700 text-slate-200 text-sm rounded-lg px-3 py-2"
          >
            {channels.map((c) => (
              <option key={c.id} value={c.id}>{c.title}</option>
            ))}
          </select>

          <select 
            value={days} 
            onChange={(e) => setDays(Number(e.target.value))}
            className="bg-slate-900 border border-slate-700 text-slate-200 text-sm rounded-lg px-3 py-2"
          >
            <option value={7}>Last 7 Days</option>
            <option value={28}>Last 28 Days</option>
            <option value={90}>Last 90 Days</option>
          </select>

          <button
            onClick={handleRunAnalysis}
            disabled={analyzing || !selectedChannel}
            className="flex items-center gap-2 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white px-4 py-2 rounded-lg text-sm font-medium transition"
          >
            <RefreshCw className={`w-4 h-4 ${analyzing ? 'animate-spin' : ''}`} />
            {analyzing ? 'Analyzing...' : 'Run Audience AI'}
          </button>
        </div>
      </div>

      {loading ? (
        <div className="py-20 text-center text-slate-500">Loading audience intelligence...</div>
      ) : !summary ? (
        <div className="py-20 text-center border border-dashed border-slate-800 rounded-xl text-slate-400">
          No audience data available. Sync comments and run audience analysis.
        </div>
      ) : (
        <>
          {/* Disclosure Notice */}
          <div className="bg-slate-900/60 border border-slate-800 p-4 rounded-xl flex items-start gap-3">
            <ShieldCheck className="w-5 h-5 text-indigo-400 shrink-0 mt-0.5" />
            <div className="text-xs text-slate-400 space-y-1">
              <span className="font-semibold text-slate-300">Audience Data Provenance:</span>
              <p>
                Metrics calculated from an analyzed sample size of <strong className="text-white">{summary.sentiment.sample_size}</strong> actual YouTube comments across the last {summary.timeframe_days} days.
                TubePilot AI never fabricates viewership demographics or claims comments represent the entirety of passive audience views.
              </p>
            </div>
          </div>

          {/* Top KPI Cards */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className="bg-slate-900 border border-slate-800 p-5 rounded-xl">
              <span className="text-xs text-slate-400 uppercase tracking-wider font-mono">Sample Size</span>
              <div className="text-2xl font-bold text-white mt-1">{summary.sentiment.sample_size} comments</div>
              <span className="text-xs text-slate-500">Analyzed in window</span>
            </div>

            <div className="bg-slate-900 border border-slate-800 p-5 rounded-xl">
              <span className="text-xs text-slate-400 uppercase tracking-wider font-mono">Positive Sentiment</span>
              <div className="text-2xl font-bold text-emerald-400 mt-1">{summary.sentiment.positive_pct}%</div>
              <span className="text-xs text-slate-500">Appreciation & Praise</span>
            </div>

            <div className="bg-slate-900 border border-slate-800 p-5 rounded-xl">
              <span className="text-xs text-slate-400 uppercase tracking-wider font-mono">Negative / Concerns</span>
              <div className="text-2xl font-bold text-rose-400 mt-1">{summary.sentiment.negative_pct}%</div>
              <span className="text-xs text-slate-500">Complaints or Friction</span>
            </div>

            <div className="bg-slate-900 border border-slate-800 p-5 rounded-xl">
              <span className="text-xs text-slate-400 uppercase tracking-wider font-mono">Viewer Reply Rate</span>
              <div className="text-2xl font-bold text-indigo-400 mt-1">{summary.reply_rate_percentage}%</div>
              <span className="text-xs text-slate-500">{summary.replied_comments} of {summary.total_comments} comments replied</span>
            </div>
          </div>

          {/* Sentiment Progress Bar */}
          <div className="bg-slate-900 border border-slate-800 p-5 rounded-xl space-y-3">
            <div className="flex justify-between text-xs text-slate-400 font-medium">
              <span>Sentiment Distribution</span>
              <span>{summary.sentiment.positive_pct}% Pos / {summary.sentiment.neutral_pct}% Neu / {summary.sentiment.negative_pct}% Neg</span>
            </div>
            <div className="h-3 w-full bg-slate-800 rounded-full flex overflow-hidden">
              <div style={{ width: `${summary.sentiment.positive_pct}%` }} className="bg-emerald-500 h-full" />
              <div style={{ width: `${summary.sentiment.neutral_pct}%` }} className="bg-slate-600 h-full" />
              <div style={{ width: `${summary.sentiment.negative_pct}%` }} className="bg-rose-500 h-full" />
            </div>

            {/* Audience Interests */}
            {summary.sentiment.audience_interests.length > 0 && (
              <div className="pt-2 flex flex-wrap items-center gap-1.5">
                <span className="text-xs text-slate-500 font-mono mr-2">Top Keywords:</span>
                {summary.sentiment.audience_interests.map((kw, i) => (
                  <span key={i} className="px-2 py-0.5 rounded bg-slate-800 text-slate-300 text-xs font-mono border border-slate-700/60">
                    {kw}
                  </span>
                ))}
              </div>
            )}
          </div>

          {/* 2-Column: FAQs and Content Demand */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* FAQs */}
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
              <h2 className="text-base font-bold text-white flex items-center gap-2">
                <HelpCircle className="w-5 h-5 text-amber-400" />
                Frequently Asked Viewer Questions ({summary.top_faqs.length})
              </h2>

              {summary.top_faqs.length === 0 ? (
                <div className="py-8 text-center text-xs text-slate-500">
                  No recurring questions clustered yet.
                </div>
              ) : (
                <div className="space-y-3">
                  {summary.top_faqs.map((faq) => (
                    <div key={faq.id} className="bg-slate-950 border border-slate-800 p-4 rounded-lg space-y-2">
                      <div className="flex items-start justify-between gap-2">
                        <span className="text-sm font-semibold text-white">{faq.question}</span>
                        <span className="px-2 py-0.5 bg-amber-500/20 text-amber-400 border border-amber-500/30 rounded text-[10px] font-mono shrink-0">
                          x{faq.frequency} Ask
                        </span>
                      </div>
                      <p className="text-xs text-slate-300 bg-slate-900/60 p-2.5 rounded border border-slate-800">
                        <strong className="text-indigo-400">Suggested Answer: </strong>
                        {faq.suggested_answer}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Content Demand Signals */}
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
              <h2 className="text-base font-bold text-white flex items-center gap-2">
                <Lightbulb className="w-5 h-5 text-emerald-400" />
                Audience Content Demand Signals ({summary.demand_signals.length})
              </h2>

              {summary.demand_signals.length === 0 ? (
                <div className="py-8 text-center text-xs text-slate-500">
                  No demand signals identified. Collect suggestions in Community inbox.
                </div>
              ) : (
                <div className="space-y-3">
                  {summary.demand_signals.map((signal) => (
                    <div key={signal.id} className="bg-slate-950 border border-slate-800 p-4 rounded-lg space-y-2">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <span className="text-sm font-semibold text-white">{signal.topic}</span>
                          <div className="flex items-center gap-2 mt-1">
                            <span className="px-2 py-0.5 bg-indigo-500/10 text-indigo-400 border border-indigo-500/20 rounded text-[10px] font-mono">
                              {signal.format}
                            </span>
                            <span className="text-xs text-slate-500">
                              Demand Score: <strong className="text-emerald-400">{signal.score}</strong>
                            </span>
                          </div>
                        </div>

                        {signal.is_converted ? (
                          <span className="px-2.5 py-1 bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 rounded text-xs font-mono flex items-center gap-1">
                            <CheckCircle className="w-3 h-3" /> Promoted
                          </span>
                        ) : (
                          <button
                            onClick={() => handleConvertTopic(signal.id)}
                            disabled={convertingId === signal.id}
                            className="flex items-center gap-1 bg-indigo-600 hover:bg-indigo-500 text-white px-3 py-1 rounded text-xs font-medium transition"
                          >
                            Convert to Topic <ArrowRight className="w-3 h-3" />
                          </button>
                        )}
                      </div>
                      <p className="text-xs text-slate-400 italic">&quot;{signal.problem}&quot;</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}

