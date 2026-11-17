'use client';

import React, { useState, useEffect } from 'react';
import Header from '@/components/layout/Header';
import { getChannels, getAnalyticsDashboard, getAIAnalyticsInsights } from '@/lib/api';
import { 
  BarChart3, 
  TrendingUp, 
  TrendingDown, 
  Users, 
  Clock, 
  Eye, 
  BrainCircuit, 
  Compass, 
  Lightbulb, 
  ShieldCheck,
  Smartphone,
  Globe2
} from 'lucide-react';

export default function AnalyticsDashboardPage() {
  const [channels, setChannels] = useState<any[]>([]);
  const [selectedChannelId, setSelectedChannelId] = useState<string>('');
  const [dateRange, setDateRange] = useState<'7D' | '28D' | '90D'>('28D');
  const [loading, setLoading] = useState(false);
  const [dashboardData, setDashboardData] = useState<any>(null);
  const [aiInsights, setAiInsights] = useState<any>(null);
  const [aiLoading, setAiLoading] = useState(false);

  useEffect(() => {
    getChannels().then((data) => {
      setChannels(data);
      if (data.length > 0) {
        setSelectedChannelId(data[0].id);
      }
    }).catch(() => {});
  }, []);

  useEffect(() => {
    if (selectedChannelId) {
      loadDashboard(selectedChannelId, dateRange);
    }
  }, [selectedChannelId, dateRange]);

  const loadDashboard = async (channelId: string, range: string) => {
    setLoading(true);
    try {
      const data = await getAnalyticsDashboard(channelId, range);
      setDashboardData(data);
    } catch (err: any) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleFetchAiInsights = async () => {
    if (!selectedChannelId) return;
    setAiLoading(true);
    try {
      const insights = await getAIAnalyticsInsights(selectedChannelId, dateRange);
      setAiInsights(insights);
    } catch (err: any) {
      alert('Failed to generate AI insights: ' + err.message);
    } finally {
      setAiLoading(false);
    }
  };

  const metrics = dashboardData?.trends?.metrics;

  return (
    <div className="flex-1 flex flex-col bg-slate-950 min-h-screen text-slate-100">
      <Header isBackendHealthy={true} />

      <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-8">
        {/* Top Control Bar */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-6">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2.5">
              <BarChart3 className="w-6 h-6 text-red-500" />
              Channel Analytics & Growth Engine
            </h1>
            <p className="text-xs text-slate-400 mt-1">
              Verified performance metrics, traffic sources, audience patterns, and explainable AI recommendations.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {/* Channel Selector */}
            {channels.length > 0 && (
              <select
                value={selectedChannelId}
                onChange={(e) => setSelectedChannelId(e.target.value)}
                className="bg-slate-900 border border-slate-800 text-xs text-slate-200 rounded-lg px-3 py-2 focus:outline-none focus:border-red-500"
              >
                {channels.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.title}
                  </option>
                ))}
              </select>
            )}

            {/* Range Toggles */}
            <div className="flex rounded-lg bg-slate-900 border border-slate-800 p-0.5 text-xs font-medium">
              {(['7D', '28D', '90D'] as const).map((r) => (
                <button
                  key={r}
                  onClick={() => setDateRange(r)}
                  className={`px-3 py-1.5 rounded-md transition-colors ${
                    dateRange === r ? 'bg-red-600 text-white' : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {r}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Data Origin Flag */}
        <div className="flex items-center justify-between bg-slate-900/60 border border-slate-800 rounded-xl px-4 py-2.5 text-xs">
          <div className="flex items-center gap-2 text-slate-300">
            <ShieldCheck className="w-4 h-4 text-emerald-400 shrink-0" />
            <span>
              Source API: <strong className="text-slate-200">{dashboardData?.trends?.data_origin || 'YOUTUBE_ANALYTICS_API'}</strong>
            </span>
          </div>
          {dashboardData?.trends?.is_synthetic && (
            <span className="text-[11px] font-mono text-amber-400 bg-amber-500/10 px-2.5 py-0.5 rounded border border-amber-500/20">
              Offline Heuristic Mode (OAuth Unconfigured)
            </span>
          )}
        </div>

        {/* 4 Primary KPI Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {/* 1. Total Views */}
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-2">
            <div className="flex items-center justify-between text-slate-400 text-xs">
              <span>Total Views</span>
              <Eye className="w-4 h-4 text-blue-400" />
            </div>
            <div className="text-2xl font-bold text-white font-mono">
              {metrics?.views?.current?.toLocaleString() || '0'}
            </div>
            <div className="flex items-center gap-1.5 text-xs">
              {metrics?.views?.growth_percentage >= 0 ? (
                <span className="text-emerald-400 flex items-center font-medium">
                  <TrendingUp className="w-3.5 h-3.5 mr-0.5" /> +{metrics?.views?.growth_percentage}%
                </span>
              ) : (
                <span className="text-red-400 flex items-center font-medium">
                  <TrendingDown className="w-3.5 h-3.5 mr-0.5" /> {metrics?.views?.growth_percentage}%
                </span>
              )}
              <span className="text-slate-500">vs prior period</span>
            </div>
          </div>

          {/* 2. Watch Time */}
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-2">
            <div className="flex items-center justify-between text-slate-400 text-xs">
              <span>Watch Time (Minutes)</span>
              <Clock className="w-4 h-4 text-emerald-400" />
            </div>
            <div className="text-2xl font-bold text-white font-mono">
              {metrics?.watch_time_minutes?.current?.toLocaleString() || '0'}
            </div>
            <div className="flex items-center gap-1.5 text-xs">
              {metrics?.watch_time_minutes?.growth_percentage >= 0 ? (
                <span className="text-emerald-400 flex items-center font-medium">
                  <TrendingUp className="w-3.5 h-3.5 mr-0.5" /> +{metrics?.watch_time_minutes?.growth_percentage}%
                </span>
              ) : (
                <span className="text-red-400 flex items-center font-medium">
                  <TrendingDown className="w-3.5 h-3.5 mr-0.5" /> {metrics?.watch_time_minutes?.growth_percentage}%
                </span>
              )}
              <span className="text-slate-500">vs prior period</span>
            </div>
          </div>

          {/* 3. Net Subscribers */}
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-2">
            <div className="flex items-center justify-between text-slate-400 text-xs">
              <span>Net Subscribers</span>
              <Users className="w-4 h-4 text-purple-400" />
            </div>
            <div className="text-2xl font-bold text-white font-mono">
              {metrics?.net_subscribers?.current >= 0 ? `+${metrics?.net_subscribers?.current}` : metrics?.net_subscribers?.current || '0'}
            </div>
            <div className="flex items-center gap-1.5 text-xs">
              <span className="text-emerald-400 flex items-center font-medium">
                <TrendingUp className="w-3.5 h-3.5 mr-0.5" /> +{metrics?.net_subscribers?.growth_percentage || 0}%
              </span>
              <span className="text-slate-500">retention trend</span>
            </div>
          </div>

          {/* 4. Avg View Duration */}
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-2">
            <div className="flex items-center justify-between text-slate-400 text-xs">
              <span>Avg View Duration</span>
              <BarChart3 className="w-4 h-4 text-amber-400" />
            </div>
            <div className="text-2xl font-bold text-white font-mono">
              {Math.floor((metrics?.avg_view_duration_seconds?.current || 0) / 60)}m {(metrics?.avg_view_duration_seconds?.current || 0) % 60}s
            </div>
            <div className="flex items-center gap-1.5 text-xs">
              <span className="text-slate-400">
                Retention: <strong className="text-slate-200">{dashboardData?.snapshot?.average_view_percentage || 45}%</strong>
              </span>
            </div>
          </div>
        </div>

        {/* Visual Breakdowns: Traffic & Devices */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Traffic Sources */}
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
            <h3 className="text-sm font-semibold text-white flex items-center gap-2">
              <Compass className="w-4 h-4 text-blue-400" />
              Traffic Sources Breakdown
            </h3>
            <div className="space-y-3">
              {Object.entries(dashboardData?.trends?.traffic_breakdown || {}).map(([source, pct]: any) => (
                <div key={source} className="space-y-1">
                  <div className="flex justify-between text-xs">
                    <span className="text-slate-300">{source}</span>
                    <span className="font-mono text-slate-400">{pct}%</span>
                  </div>
                  <div className="w-full bg-slate-950 h-2 rounded-full overflow-hidden">
                    <div className="bg-blue-500 h-full rounded-full" style={{ width: `${pct}%` }} />
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Device Types */}
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
            <h3 className="text-sm font-semibold text-white flex items-center gap-2">
              <Smartphone className="w-4 h-4 text-purple-400" />
              Device Type Distribution
            </h3>
            <div className="space-y-3">
              {Object.entries(dashboardData?.trends?.device_breakdown || {}).map(([dev, pct]: any) => (
                <div key={dev} className="space-y-1">
                  <div className="flex justify-between text-xs">
                    <span className="text-slate-300">{dev}</span>
                    <span className="font-mono text-slate-400">{pct}%</span>
                  </div>
                  <div className="w-full bg-slate-950 h-2 rounded-full overflow-hidden">
                    <div className="bg-purple-500 h-full rounded-full" style={{ width: `${pct}%` }} />
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* AI Analytics Assistant Panel */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div>
              <h2 className="text-base font-bold text-white flex items-center gap-2">
                <BrainCircuit className="w-5 h-5 text-amber-400" />
                AI Analytics Assistant
              </h2>
              <p className="text-xs text-slate-400 mt-0.5">
                Analyzes channel telemetry to synthesize explainable retention findings and recommended topic pivots.
              </p>
            </div>

            <button
              onClick={handleFetchAiInsights}
              disabled={aiLoading}
              className="bg-red-600 hover:bg-red-500 disabled:opacity-50 text-white font-medium px-4 py-2 rounded-lg text-xs transition-colors flex items-center gap-2 self-start"
            >
              <Lightbulb className="w-3.5 h-3.5" />
              {aiLoading ? 'Synthesizing Patterns...' : 'Run AI Analysis'}
            </button>
          </div>

          {aiInsights ? (
            <div className="space-y-6 pt-2 border-t border-slate-800">
              {/* Evidence-Backed Recommendations */}
              <div className="space-y-3">
                <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider">
                  Observed Evidence & Recommendations:
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {aiInsights.recommendations?.map((rec: any, idx: number) => (
                    <div key={idx} className="bg-slate-950 border border-slate-800 rounded-lg p-4 space-y-2">
                      <span className="text-[10px] font-mono font-medium px-2 py-0.5 rounded bg-blue-500/10 text-blue-400 border border-blue-500/20">
                        {rec.type}
                      </span>
                      <p className="text-xs text-slate-200 font-medium">{rec.finding}</p>
                      <p className="text-[11px] text-slate-400 font-mono">📊 Evidence: {rec.evidence}</p>
                      <p className="text-xs text-emerald-400">💡 Action: {rec.action}</p>
                    </div>
                  ))}
                </div>
              </div>

              {/* Recommended Topics */}
              {aiInsights.suggested_topics && (
                <div className="space-y-3 pt-4 border-t border-slate-800">
                  <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider">
                    Data-Driven Topic Opportunities:
                  </h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {aiInsights.suggested_topics.map((item: any, idx: number) => (
                      <div key={idx} className="bg-slate-950 border border-slate-800 rounded-lg p-3.5">
                        <span className="text-xs font-semibold text-white block">{item.topic}</span>
                        <span className="text-[11px] text-slate-400 mt-1 block">Why: {item.rationale}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <p className="text-[11px] text-slate-500 italic">
                {aiInsights.disclaimer}
              </p>
            </div>
          ) : (
            <div className="bg-slate-950 border border-slate-800/80 rounded-lg p-6 text-center text-xs text-slate-400">
              Click &quot;Run AI Analysis&quot; above to evaluate retention patterns and generate evidence-backed growth actions.
            </div>
          )}
        </div>
      </main>
    </div>
  );
}

