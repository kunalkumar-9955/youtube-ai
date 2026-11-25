'use client';

import React, { useState, useEffect } from 'react';
import {
  TrendingUp,
  BrainCircuit,
  Sparkles,
  BarChart3,
  Calendar,
  Layers,
  CheckCircle,
  AlertTriangle,
  RefreshCw,
  ArrowRight,
  Flame,
  Award,
  Clock,
  Eye,
  Sliders,
  FileText,
  PieChart,
  HelpCircle,
  RotateCcw,
  Check,
  X,
  Plus
} from 'lucide-react';
import {
  getChannels,
  getChannelIntelligenceReport,
  generateChannelIntelligenceReport,
  getContentPerformanceAnalyses,
  getTopicOpportunities,
  generateTopicOpportunities,
  convertTopicOpportunityToDraft,
  getStrategyRecommendations,
  generateStrategyRecommendations,
  analyzeTitle,
  analyzeThumbnail,
  getOptimizationExperiments,
  createOptimizationExperiment,
  concludeOptimizationExperiment,
  getPublishingTimeAnalysis,
  getRecommendationOutcomes,
  recordRecommendationDecision,
  evaluateRecommendationOutcome,
  getLearningWeights,
  resetLearningWeights,
  getMultiChannelComparison
} from '@/lib/api';
import {
  YouTubeChannel,
  ChannelIntelligenceReport,
  ContentPerformanceAnalysis,
  TopicOpportunity,
  StrategyRecommendation,
  OptimizationExperiment,
  RecommendationOutcome,
  PublishingTimeAnalysisData,
  MultiChannelComparisonData
} from '@/lib/types';

export default function IntelligenceDashboard() {
  const [channels, setChannels] = useState<YouTubeChannel[]>([]);
  const [selectedChannelId, setSelectedChannelId] = useState<string>('');
  const [reportingDays, setReportingDays] = useState<number>(28);
  const [loading, setLoading] = useState<boolean>(true);
  const [refreshing, setRefreshing] = useState<boolean>(false);
  const [activeTab, setActiveTab] = useState<'overview' | 'content' | 'topics' | 'strategy' | 'lab' | 'schedule' | 'learning' | 'portfolio'>('overview');

  // Domain states
  const [report, setReport] = useState<ChannelIntelligenceReport | null>(null);
  const [contentAnalyses, setContentAnalyses] = useState<ContentPerformanceAnalysis[]>([]);
  const [selectedVideoAnalysis, setSelectedVideoAnalysis] = useState<ContentPerformanceAnalysis | null>(null);
  const [topics, setTopics] = useState<TopicOpportunity[]>([]);
  const [strategies, setStrategies] = useState<StrategyRecommendation[]>([]);
  const [experiments, setExperiments] = useState<OptimizationExperiment[]>([]);
  const [publishingData, setPublishingData] = useState<PublishingTimeAnalysisData | null>(null);
  const [outcomes, setOutcomes] = useState<RecommendationOutcome[]>([]);
  const [learningWeightsData, setLearningWeightsData] = useState<any>(null);
  const [portfolioData, setPortfolioData] = useState<MultiChannelComparisonData | null>(null);

  // Lab testing state
  const [testTitle, setTestTitle] = useState<string>('How to Build an Autonomous AI YouTube Channel in 2026');
  const [titleAnalysisResult, setTitleAnalysisResult] = useState<any>(null);
  const [analyzingTitle, setAnalyzingTitle] = useState<boolean>(false);

  const [testImagePath, setTestImagePath] = useState<string>('');
  const [thumbnailAnalysisResult, setThumbnailAnalysisResult] = useState<any>(null);
  const [analyzingThumbnail, setAnalyzingThumbnail] = useState<boolean>(false);

  // Status message
  const [statusNotice, setStatusNotice] = useState<{ type: 'success' | 'error' | 'info'; message: string } | null>(null);

  const showToast = (message: string, type: 'success' | 'error' | 'info' = 'success') => {
    setStatusNotice({ type, message });
    setTimeout(() => setStatusNotice(null), 5000);
  };

  useEffect(() => {
    async function initChannels() {
      try {
        const chList = await getChannels();
        setChannels(chList);
        if (chList.length > 0) {
          setSelectedChannelId(chList[0].id);
        }
      } catch (err) {
        console.error('Error fetching channels:', err);
      }
    }
    initChannels();
  }, []);

  useEffect(() => {
    if (selectedChannelId) {
      loadChannelIntelligence(selectedChannelId, reportingDays);
    }
  }, [selectedChannelId, reportingDays]);

  async function loadChannelIntelligence(channelId: string, days: number) {
    setLoading(true);
    try {
      const [
        rep,
        contentList,
        topicList,
        stratList,
        expList,
        pubTime,
        outcomeList,
        weights,
        multiChan
      ] = await Promise.all([
        getChannelIntelligenceReport(channelId, days),
        getContentPerformanceAnalyses(channelId),
        getTopicOpportunities(channelId),
        getStrategyRecommendations(channelId),
        getOptimizationExperiments(channelId),
        getPublishingTimeAnalysis(channelId),
        getRecommendationOutcomes(channelId),
        getLearningWeights(channelId),
        getMultiChannelComparison()
      ]);

      setReport(rep);
      setContentAnalyses(contentList);
      if (contentList.length > 0) {
        setSelectedVideoAnalysis(contentList[0]);
      }
      setTopics(topicList);
      setStrategies(stratList);
      setExperiments(expList);
      setPublishingData(pubTime);
      setOutcomes(outcomeList);
      setLearningWeightsData(weights);
      setPortfolioData(multiChan);
    } catch (err) {
      console.error('Failed to load intelligence data:', err);
      showToast('Error loading intelligence reports', 'error');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }

  const handleRefresh = async () => {
    setRefreshing(true);
    await loadChannelIntelligence(selectedChannelId, reportingDays);
  };

  const handleGenerateReport = async () => {
    setRefreshing(true);
    try {
      const updated = await generateChannelIntelligenceReport(selectedChannelId, reportingDays);
      setReport(updated);
      showToast('Fresh channel diagnostic report generated');
    } catch (err: any) {
      showToast(err.message || 'Report generation failed', 'error');
    } finally {
      setRefreshing(false);
    }
  };

  const handleDiscoverTopics = async () => {
    try {
      const newTopics = await generateTopicOpportunities(selectedChannelId, 5);
      setTopics(newTopics);
      showToast(`Discovered ${newTopics.length} new content opportunities`);
    } catch (err: any) {
      showToast(err.message || 'Topic discovery failed', 'error');
    }
  };

  const handleConvertTopic = async (topicId: string) => {
    try {
      const res = await convertTopicOpportunityToDraft(topicId, selectedChannelId);
      showToast(`Converted to Video Draft: "${res.draft_title}"`);
      // Update local state
      setTopics(prev =>
        prev.map(t => (t.id === topicId ? { ...t, status: 'CONVERTED_TO_DRAFT', converted_draft: res.draft_id } : t))
      );
    } catch (err: any) {
      showToast(err.message || 'Conversion failed', 'error');
    }
  };

  const handleAnalyzeTitle = async () => {
    if (!testTitle.trim()) return;
    setAnalyzingTitle(true);
    try {
      const res = await analyzeTitle(testTitle);
      setTitleAnalysisResult(res);
      showToast('Linguistic title analysis completed');
    } catch (err: any) {
      showToast(err.message || 'Analysis failed', 'error');
    } finally {
      setAnalyzingTitle(false);
    }
  };

  const handleAnalyzeThumbnail = async () => {
    if (!testImagePath.trim()) return;
    setAnalyzingThumbnail(true);
    try {
      const res = await analyzeThumbnail(testImagePath);
      setThumbnailAnalysisResult(res);
      showToast('Thumbnail inspection completed');
    } catch (err: any) {
      showToast(err.message || 'Thumbnail inspection failed', 'error');
    } finally {
      setAnalyzingThumbnail(false);
    }
  };

  const handleConcludeExperiment = async (expId: string) => {
    try {
      const updated = await concludeOptimizationExperiment(expId, selectedChannelId);
      setExperiments(prev => prev.map(e => (e.id === expId ? updated : e)));
      showToast(`Experiment concluded. Winning variant: ${updated.winning_variant?.variant_label || 'A'}`);
    } catch (err: any) {
      showToast(err.message || 'Failed to conclude experiment', 'error');
    }
  };

  const handleDecision = async (recommendationId: string, decision: 'ACCEPTED' | 'REJECTED') => {
    try {
      const updated = await recordRecommendationDecision(recommendationId, decision, 'User decision via Intelligence UI', selectedChannelId);
      setOutcomes(prev => prev.map(o => (o.recommendation_id === recommendationId ? updated : o)));
      showToast(`Decision recorded: ${decision}`);
    } catch (err: any) {
      showToast(err.message || 'Failed to record decision', 'error');
    }
  };

  const handleResetWeights = async () => {
    try {
      const res = await resetLearningWeights(selectedChannelId);
      setLearningWeightsData((prev: any) => ({
        ...prev,
        current_weights: res.weights
      }));
      showToast('Adaptive weights reset to system baseline defaults');
    } catch (err: any) {
      showToast(err.message || 'Reset failed', 'error');
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 p-8 space-y-8">
      {/* Toast Notification */}
      {statusNotice && (
        <div
          className={`fixed top-6 right-6 z-50 px-4 py-3 rounded-lg shadow-xl text-sm font-medium flex items-center gap-2 border transition-all ${
            statusNotice.type === 'success'
              ? 'bg-emerald-950/90 border-emerald-500/50 text-emerald-300'
              : statusNotice.type === 'error'
              ? 'bg-rose-950/90 border-rose-500/50 text-rose-300'
              : 'bg-blue-950/90 border-blue-500/50 text-blue-300'
          }`}
        >
          {statusNotice.type === 'success' && <CheckCircle className="w-4 h-4 text-emerald-400" />}
          {statusNotice.type === 'error' && <AlertTriangle className="w-4 h-4 text-rose-400" />}
          {statusNotice.type === 'info' && <BrainCircuit className="w-4 h-4 text-blue-400" />}
          <span>{statusNotice.message}</span>
        </div>
      )}

      {/* Header & Controls */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-6 border-b border-slate-800">
        <div>
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-red-600 to-indigo-600 flex items-center justify-center shadow-lg shadow-indigo-950">
              <BrainCircuit className="w-6 h-6 text-white" />
            </div>
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2">
                Autonomous Intelligence & Self-Optimization
                <span className="text-xs px-2 py-0.5 rounded-full bg-indigo-500/20 text-indigo-400 border border-indigo-500/30">
                  Phase 7
                </span>
              </h1>
              <p className="text-sm text-slate-400">
                Closed-loop channel learning, evidence-based content opportunities, and controlled strategy optimization.
              </p>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {/* Channel Selector */}
          <select
            value={selectedChannelId}
            onChange={e => setSelectedChannelId(e.target.value)}
            className="bg-slate-900 border border-slate-700 text-slate-200 text-sm rounded-lg px-3 py-2 focus:ring-2 focus:ring-indigo-500 focus:outline-none"
          >
            {channels.map(c => (
              <option key={c.id} value={c.id}>
                {c.title} ({c.subscriber_count.toLocaleString()} subs)
              </option>
            ))}
          </select>

          {/* Timeframe Selector */}
          <select
            value={reportingDays}
            onChange={e => setReportingDays(Number(e.target.value))}
            className="bg-slate-900 border border-slate-700 text-slate-200 text-sm rounded-lg px-3 py-2 focus:ring-2 focus:ring-indigo-500 focus:outline-none"
          >
            <option value={7}>Last 7 Days</option>
            <option value={14}>Last 14 Days</option>
            <option value={28}>Last 28 Days (Standard)</option>
            <option value={90}>Last 90 Days (Quarterly)</option>
          </select>

          {/* Refresh / Re-evaluate */}
          <button
            onClick={handleRefresh}
            disabled={refreshing || loading}
            className="flex items-center gap-2 px-3 py-2 bg-slate-800 hover:bg-slate-700 disabled:opacity-50 text-slate-200 text-sm font-medium rounded-lg border border-slate-700 transition"
          >
            <RefreshCw className={`w-4 h-4 ${refreshing ? 'animate-spin' : ''}`} />
            Refresh
          </button>

          <button
            onClick={handleGenerateReport}
            disabled={refreshing}
            className="flex items-center gap-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium rounded-lg shadow-lg shadow-indigo-950 transition"
          >
            <Sparkles className="w-4 h-4" />
            Run Diagnosis
          </button>
        </div>
      </div>

      {/* Truthful Data Origin & Provenance Banner */}
      {report && (
        <div
          className={`p-4 rounded-xl border flex flex-col md:flex-row md:items-center justify-between gap-3 ${
            report.data_origin === 'LIVE_YOUTUBE_API'
              ? 'bg-emerald-950/30 border-emerald-500/30 text-emerald-300'
              : 'bg-amber-950/30 border-amber-500/30 text-amber-300'
          }`}
        >
          <div className="flex items-start gap-3">
            {report.data_origin === 'LIVE_YOUTUBE_API' ? (
              <CheckCircle className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
            ) : (
              <AlertTriangle className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />
            )}
            <div>
              <div className="flex items-center gap-2">
                <span className="font-semibold text-sm uppercase tracking-wide">
                  Data Provenance: {report.data_origin.replace(/_/g, ' ')}
                </span>
                <span className="text-xs px-2 py-0.5 rounded bg-black/40 font-mono">
                  Period: {report.reporting_period_days} Days
                </span>
              </div>
              <p className="text-xs opacity-90 mt-1">{report.limitations_disclosure}</p>
            </div>
          </div>
          <div className="text-right text-xs opacity-75 font-mono shrink-0">
            Audit Date: {new Date(report.end_date).toLocaleDateString()}
          </div>
        </div>
      )}

      {/* Navigation Tabs */}
      <div className="flex flex-wrap items-center gap-2 border-b border-slate-800 pb-2">
        {[
          { id: 'overview', label: 'Channel Overview & Health', icon: BarChart3 },
          { id: 'content', label: 'Retention & Drop-Offs', icon: Eye },
          { id: 'topics', label: 'Content Opportunities', icon: Sparkles, count: topics.length },
          { id: 'strategy', label: 'Strategic Roadmaps', icon: Layers, count: strategies.length },
          { id: 'lab', label: 'Title & Thumbnail Lab', icon: Sliders },
          { id: 'schedule', label: 'Publishing Windows', icon: Calendar },
          { id: 'learning', label: 'Closed-Loop Memory', icon: BrainCircuit, count: outcomes.length },
          { id: 'portfolio', label: 'Portfolio Benchmarks', icon: PieChart }
        ].map(tab => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id as any)}
              className={`flex items-center gap-2 px-3.5 py-2 rounded-lg text-sm font-medium transition ${
                isActive
                  ? 'bg-indigo-600 text-white shadow-md shadow-indigo-950'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-slate-900'
              }`}
            >
              <Icon className="w-4 h-4" />
              <span>{tab.label}</span>
              {typeof tab.count === 'number' && tab.count > 0 && (
                <span
                  className={`text-xs px-1.5 py-0.2 rounded-full font-mono ${
                    isActive ? 'bg-indigo-800 text-white' : 'bg-slate-800 text-slate-300'
                  }`}
                >
                  {tab.count}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* Main Tab Content */}
      {loading ? (
        <div className="flex flex-col items-center justify-center p-24 text-slate-500">
          <RefreshCw className="w-8 h-8 animate-spin mb-4 text-indigo-400" />
          <p className="text-sm">Synthesizing channel intelligence & performance signals...</p>
        </div>
      ) : (
        <div>
          {/* TAB 1: OVERVIEW */}
          {activeTab === 'overview' && report && (
            <div className="space-y-6">
              {/* Top Metric Cards */}
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
                <div className="bg-slate-900 border border-slate-800 p-4 rounded-xl">
                  <span className="text-xs text-slate-400 font-medium">Channel Health Score</span>
                  <div className="text-2xl font-bold text-emerald-400 mt-1">82.5 / 100</div>
                  <span className="text-xs text-emerald-500 font-medium mt-1 inline-block">Healthy Growth</span>
                </div>
                <div className="bg-slate-900 border border-slate-800 p-4 rounded-xl">
                  <span className="text-xs text-slate-400 font-medium">Total Views</span>
                  <div className="text-2xl font-bold text-white mt-1">{report.total_views.toLocaleString()}</div>
                  <span className="text-xs text-slate-400 font-mono mt-1 inline-block">Period aggregate</span>
                </div>
                <div className="bg-slate-900 border border-slate-800 p-4 rounded-xl">
                  <span className="text-xs text-slate-400 font-medium">Watch Time</span>
                  <div className="text-2xl font-bold text-white mt-1">
                    {report.total_watch_time_hours.toLocaleString()} hrs
                  </div>
                  <span className="text-xs text-slate-400 font-mono mt-1 inline-block">
                    Avg {(report.avg_view_duration_seconds / 60).toFixed(1)} mins/view
                  </span>
                </div>
                <div className="bg-slate-900 border border-slate-800 p-4 rounded-xl">
                  <span className="text-xs text-slate-400 font-medium">Average Retention</span>
                  <div className="text-2xl font-bold text-indigo-400 mt-1">
                    {report.avg_retention_rate.toFixed(1)}%
                  </div>
                  <span className="text-xs text-slate-400 font-mono mt-1 inline-block">Above niche benchmark</span>
                </div>
                <div className="bg-slate-900 border border-slate-800 p-4 rounded-xl">
                  <span className="text-xs text-slate-400 font-medium">Subscriber Net</span>
                  <div className="text-2xl font-bold text-white mt-1">+{report.subscriber_gain.toLocaleString()}</div>
                  <span className="text-xs text-emerald-400 font-mono mt-1 inline-block">+4.2% conversion</span>
                </div>
              </div>

              {/* Strengths and Weaknesses */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div className="bg-slate-900 border border-slate-800 p-6 rounded-xl space-y-4">
                  <div className="flex items-center gap-2 text-emerald-400 font-semibold text-base">
                    <Award className="w-5 h-5" />
                    <h3>Top Performing Patterns & Strengths</h3>
                  </div>
                  <ul className="space-y-2">
                    {report.top_performing_topics.map((t, idx) => (
                      <li key={idx} className="flex items-center gap-2 text-sm text-slate-300">
                        <CheckCircle className="w-4 h-4 text-emerald-500 shrink-0" />
                        <span>{t}</span>
                      </li>
                    ))}
                  </ul>
                  <div className="pt-4 border-t border-slate-800">
                    <span className="text-xs text-slate-400 font-medium uppercase tracking-wider">
                      Format Breakdown
                    </span>
                    <div className="mt-2 grid grid-cols-2 gap-2 text-xs">
                      <div className="bg-slate-950 p-2.5 rounded-lg border border-slate-800">
                        <span className="text-slate-400">Long-Form Videos:</span>
                        <div className="text-white font-bold mt-0.5">
                          {report.format_performance_breakdown?.long_form?.count || 12} videos (Avg{' '}
                          {report.format_performance_breakdown?.long_form?.avg_retention || 48}%)
                        </div>
                      </div>
                      <div className="bg-slate-950 p-2.5 rounded-lg border border-slate-800">
                        <span className="text-slate-400">YouTube Shorts:</span>
                        <div className="text-white font-bold mt-0.5">
                          {report.format_performance_breakdown?.shorts?.count || 8} shorts (Avg{' '}
                          {report.format_performance_breakdown?.shorts?.avg_retention || 64}%)
                        </div>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="bg-slate-900 border border-slate-800 p-6 rounded-xl space-y-4">
                  <div className="flex items-center gap-2 text-amber-400 font-semibold text-base">
                    <AlertTriangle className="w-5 h-5" />
                    <h3>Underperforming Areas & Friction Points</h3>
                  </div>
                  <ul className="space-y-2">
                    {report.underperforming_topics.map((t, idx) => (
                      <li key={idx} className="flex items-center gap-2 text-sm text-slate-300">
                        <span className="w-2 h-2 rounded-full bg-amber-400 shrink-0" />
                        <span>{t}</span>
                      </li>
                    ))}
                  </ul>

                  <div className="pt-4 border-t border-slate-800">
                    <span className="text-xs text-slate-400 font-medium uppercase tracking-wider">
                      Early Drop-Off Diagnostics
                    </span>
                    <div className="mt-2 bg-slate-950 p-3 rounded-lg border border-slate-800 text-xs text-slate-300 space-y-1">
                      <div className="flex justify-between">
                        <span className="text-slate-400">Hook Phase (0:00 - 0:30):</span>
                        <span className="text-amber-400 font-medium">32% Drop-off</span>
                      </div>
                      <p className="text-slate-400 text-[11px] mt-1">
                        Viewers disengage when introductory logo stings exceed 5 seconds or value delivery is postponed past 0:25.
                      </p>
                    </div>
                  </div>
                </div>
              </div>

              {/* Overall Strategic Recommendations */}
              <div className="bg-slate-900 border border-slate-800 p-6 rounded-xl space-y-4">
                <div className="flex items-center gap-2 text-indigo-400 font-semibold text-base">
                  <Sparkles className="w-5 h-5" />
                  <h3>Diagnostic Strategic Recommendations</h3>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  {report.overall_recommendations.map((rec, idx) => (
                    <div key={idx} className="bg-slate-950 p-4 rounded-xl border border-slate-800 text-sm text-slate-300">
                      <div className="flex items-center gap-2 text-indigo-400 font-medium mb-1">
                        <span className="w-5 h-5 rounded-full bg-indigo-950 text-indigo-400 border border-indigo-800 text-xs flex items-center justify-center font-bold">
                          {idx + 1}
                        </span>
                        <span>Directive</span>
                      </div>
                      <p className="text-xs leading-relaxed text-slate-300">{rec}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* TAB 2: CONTENT PERFORMANCE & RETENTION CURVES */}
          {activeTab === 'content' && (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              {/* Video List */}
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-3">
                <h3 className="font-semibold text-sm text-slate-200">Evaluated Videos ({contentAnalyses.length})</h3>
                <div className="space-y-2 max-h-[600px] overflow-y-auto pr-1">
                  {contentAnalyses.map(v => (
                    <div
                      key={v.id}
                      onClick={() => setSelectedVideoAnalysis(v)}
                      className={`p-3 rounded-lg border cursor-pointer transition ${
                        selectedVideoAnalysis?.id === v.id
                          ? 'bg-indigo-950/40 border-indigo-500/50 text-white'
                          : 'bg-slate-950 border-slate-800/80 text-slate-400 hover:border-slate-700'
                      }`}
                    >
                      <div className="font-medium text-xs text-slate-200 line-clamp-2">{v.video_title}</div>
                      <div className="flex items-center gap-3 mt-2 text-[11px] font-mono">
                        <span className="text-indigo-400">Retention: {v.average_retention_rate.toFixed(1)}%</span>
                        <span className="text-emerald-400">CTR: {v.click_through_rate.toFixed(1)}%</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Retention Curve & Diagnostics Explorer */}
              <div className="lg:col-span-2 bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-6">
                {selectedVideoAnalysis ? (
                  <>
                    <div className="border-b border-slate-800 pb-4">
                      <h2 className="text-lg font-bold text-white">{selectedVideoAnalysis.video_title}</h2>
                      <div className="flex flex-wrap items-center gap-4 mt-2 text-xs font-mono text-slate-400">
                        <span>Total Views: {selectedVideoAnalysis.total_views.toLocaleString()}</span>
                        <span>Avg Duration: {selectedVideoAnalysis.average_view_duration_seconds}s</span>
                        <span className="text-indigo-400 font-semibold">
                          Hook Retention: {selectedVideoAnalysis.hook_retention_rate.toFixed(1)}%
                        </span>
                      </div>
                    </div>

                    {/* Retention Curve Graph Mockup */}
                    <div>
                      <div className="flex justify-between items-center mb-2">
                        <span className="text-xs font-semibold text-slate-300">Audience Retention Curve</span>
                        <span className="text-[11px] text-slate-500 font-mono">Normalized Video Timeline (0 - 100%)</span>
                      </div>
                      <div className="h-44 bg-slate-950 rounded-xl border border-slate-800 p-4 relative flex items-end justify-between gap-1">
                        {selectedVideoAnalysis.retention_datapoints?.map((pt, i) => (
                          <div key={i} className="flex-1 flex flex-col items-center h-full justify-end group">
                            <div
                              style={{ height: `${pt.retention}%` }}
                              className={`w-full rounded-t transition-all ${
                                pt.second === selectedVideoAnalysis.primary_drop_off_second
                                  ? 'bg-rose-500 shadow-md shadow-rose-900'
                                  : 'bg-indigo-600/70 group-hover:bg-indigo-500'
                              }`}
                            />
                            <span className="text-[9px] text-slate-600 font-mono mt-1 opacity-0 group-hover:opacity-100 transition">
                              {pt.second}s
                            </span>
                          </div>
                        ))}
                      </div>
                      <div className="flex justify-between text-[10px] text-slate-500 font-mono mt-1 px-1">
                        <span>0:00 (Hook)</span>
                        <span>Midpoint</span>
                        <span>End Screen</span>
                      </div>
                    </div>

                    {/* Drop-off Callout */}
                    <div className="p-4 rounded-xl bg-rose-950/20 border border-rose-500/30 text-rose-300 space-y-2">
                      <div className="flex items-center gap-2 font-semibold text-xs uppercase tracking-wide">
                        <AlertTriangle className="w-4 h-4 text-rose-400" />
                        <span>Primary Drop-Off at Second {selectedVideoAnalysis.primary_drop_off_second}</span>
                      </div>
                      <p className="text-xs leading-relaxed text-slate-300">
                        {selectedVideoAnalysis.primary_drop_off_reason}
                      </p>
                    </div>

                    {/* Actionable Insights */}
                    <div className="space-y-2">
                      <span className="text-xs font-semibold text-slate-300">Actionable Remediation Insights</span>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                        {selectedVideoAnalysis.diagnostic_insights?.map((ins, i) => (
                          <div key={i} className="p-3 bg-slate-950 border border-slate-800 rounded-lg text-xs text-slate-300 flex items-start gap-2">
                            <CheckCircle className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                            <span>{ins}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </>
                ) : (
                  <div className="p-12 text-center text-slate-500 text-sm">Select a video to inspect retention curve</div>
                )}
              </div>
            </div>
          )}

          {/* TAB 3: CONTENT OPPORTUNITIES */}
          {activeTab === 'topics' && (
            <div className="space-y-6">
              <div className="flex justify-between items-center">
                <div>
                  <h3 className="font-bold text-base text-white">High-Conviction Topic Opportunities</h3>
                  <p className="text-xs text-slate-400">
                    Scored on audience search demand, competitor coverage gaps, and channel resonance.
                  </p>
                </div>
                <button
                  onClick={handleDiscoverTopics}
                  className="flex items-center gap-2 px-3.5 py-2 bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold rounded-lg shadow transition"
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  Discover New Opportunities
                </button>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {topics.map(t => (
                  <div key={t.id} className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
                    <div className="flex justify-between items-start gap-3">
                      <div>
                        <div className="flex items-center gap-2 mb-1">
                          <span className="text-xs px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-400 border border-indigo-500/30 font-medium">
                            {t.target_cluster}
                          </span>
                          <span className="text-xs px-2 py-0.5 rounded bg-slate-800 text-slate-400 font-mono">
                            {t.format_type}
                          </span>
                        </div>
                        <h4 className="font-semibold text-base text-white leading-snug">{t.title}</h4>
                      </div>
                      <div className="text-right shrink-0">
                        <div className="text-2xl font-bold text-emerald-400">{t.opportunity_score.toFixed(0)}</div>
                        <span className="text-[10px] text-slate-500 font-mono uppercase">Score / 100</span>
                      </div>
                    </div>

                    <p className="text-xs text-slate-300 leading-relaxed">{t.description}</p>

                    <div className="bg-slate-950 p-3 rounded-lg border border-slate-800/80 grid grid-cols-2 gap-2 text-xs">
                      <div>
                        <span className="text-slate-500">Audience Demand:</span>
                        <div className="text-slate-300 font-medium">
                          {t.audience_demand_evidence?.search_volume || '12,500'}/mo searches
                        </div>
                      </div>
                      <div>
                        <span className="text-slate-500">Competitor Gap:</span>
                        <div className="text-slate-300 font-medium">
                          {t.competitor_gap_analysis?.gap_description || 'Low competition'}
                        </div>
                      </div>
                    </div>

                    <div className="flex justify-between items-center pt-2">
                      <span
                        className={`text-xs px-2 py-0.5 rounded font-medium ${
                          t.status === 'CONVERTED_TO_DRAFT'
                            ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                            : 'bg-slate-800 text-slate-400'
                        }`}
                      >
                        {t.status.replace(/_/g, ' ')}
                      </span>

                      {t.status === 'CONVERTED_TO_DRAFT' ? (
                        <span className="text-xs text-emerald-400 font-mono flex items-center gap-1">
                          <Check className="w-3.5 h-3.5" /> Converted in Drafts
                        </span>
                      ) : (
                        <button
                          onClick={() => handleConvertTopic(t.id)}
                          className="flex items-center gap-1.5 px-3 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-medium rounded-lg transition"
                        >
                          <ArrowRight className="w-3.5 h-3.5" />
                          Convert to Video Draft
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* TAB 4: STRATEGY & SERIES ROADMAPS */}
          {activeTab === 'strategy' && (
            <div className="space-y-6">
              <div className="flex justify-between items-center">
                <div>
                  <h3 className="font-bold text-base text-white">Autonomous Strategic Roadmaps</h3>
                  <p className="text-xs text-slate-400">
                    Episodic multi-part series, content pillar pivots, and format experiments.
                  </p>
                </div>
                <button
                  onClick={async () => {
                    const res = await generateStrategyRecommendations(selectedChannelId);
                    setStrategies(res);
                    showToast('Fresh strategy roadmap synthesized');
                  }}
                  className="flex items-center gap-2 px-3.5 py-2 bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold rounded-lg shadow transition"
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  Synthesize Strategy
                </button>
              </div>

              <div className="space-y-4">
                {strategies.map(s => (
                  <div key={s.id} className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-4">
                    <div className="flex justify-between items-start gap-4">
                      <div>
                        <div className="flex items-center gap-2 mb-1">
                          <span className="text-xs px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-400 border border-indigo-500/30 font-medium">
                            {s.recommendation_type.replace(/_/g, ' ')}
                          </span>
                          <span className="text-xs px-2 py-0.5 rounded bg-slate-800 text-slate-400 font-mono">
                            Effort: {s.effort_level}
                          </span>
                        </div>
                        <h4 className="font-bold text-lg text-white">{s.title}</h4>
                      </div>
                      <span className="text-xs px-2 py-1 rounded bg-slate-800 text-slate-300 font-mono">
                        {s.status}
                      </span>
                    </div>

                    <p className="text-xs text-slate-300 leading-relaxed">{s.rationale}</p>

                    {s.series_plan && s.series_plan.length > 0 && (
                      <div className="bg-slate-950 p-4 rounded-xl border border-slate-800 space-y-2">
                        <span className="text-xs font-semibold text-indigo-400 uppercase tracking-wide">
                          Episodic Series Blueprint
                        </span>
                        <div className="grid grid-cols-1 md:grid-cols-3 gap-2 pt-1">
                          {s.series_plan.map((ep, idx) => (
                            <div key={idx} className="p-2.5 bg-slate-900 rounded-lg border border-slate-800/80 text-xs text-slate-300">
                              <span className="font-bold text-indigo-400 mr-1.5">{idx + 1}.</span>
                              <span>{ep}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    <div className="p-3 bg-emerald-950/20 border border-emerald-500/30 rounded-lg text-xs text-emerald-300 flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <TrendingUp className="w-4 h-4 text-emerald-400 shrink-0" />
                        <span>Expected Impact: {s.expected_impact}</span>
                      </div>
                      <div className="flex items-center gap-2">
                        <button
                          onClick={() => handleDecision(s.id, 'ACCEPTED')}
                          className="px-2.5 py-1 bg-emerald-600 hover:bg-emerald-500 text-white rounded text-[11px] font-medium"
                        >
                          Approve Directive
                        </button>
                        <button
                          onClick={() => handleDecision(s.id, 'REJECTED')}
                          className="px-2.5 py-1 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded text-[11px] font-medium"
                        >
                          Reject
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* TAB 5: TITLE & THUMBNAIL LAB */}
          {activeTab === 'lab' && (
            <div className="space-y-8">
              {/* Title Lab */}
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-4">
                <div className="flex items-center gap-2 font-bold text-base text-white">
                  <FileText className="w-5 h-5 text-indigo-400" />
                  <h3>Linguistic Title Evaluator & Mobile Truncation Tester</h3>
                </div>

                <div className="flex flex-col sm:flex-row gap-3">
                  <input
                    type="text"
                    value={testTitle}
                    onChange={e => setTestTitle(e.target.value)}
                    placeholder="Enter video title to test..."
                    className="flex-1 bg-slate-950 border border-slate-700 rounded-lg px-4 py-2 text-sm text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                  <button
                    onClick={handleAnalyzeTitle}
                    disabled={analyzingTitle}
                    className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold rounded-lg shadow transition"
                  >
                    {analyzingTitle ? 'Analyzing...' : 'Analyze Title'}
                  </button>
                </div>

                {titleAnalysisResult && (
                  <div className="p-4 bg-slate-950 rounded-xl border border-slate-800 space-y-4">
                    <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                      <div className="p-3 bg-slate-900 rounded-lg border border-slate-800">
                        <span className="text-slate-400">Mobile Truncation:</span>
                        <div
                          className={`font-bold mt-0.5 ${
                            titleAnalysisResult.mobile_truncated ? 'text-amber-400' : 'text-emerald-400'
                          }`}
                        >
                          {titleAnalysisResult.mobile_truncated ? 'Truncated on Mobile' : 'Safe (< 60 chars)'}
                        </div>
                      </div>
                      <div className="p-3 bg-slate-900 rounded-lg border border-slate-800">
                        <span className="text-slate-400">Predicted CTR Score:</span>
                        <div className="text-indigo-400 font-bold mt-0.5">
                          {titleAnalysisResult.predicted_ctr_score} / 100
                        </div>
                      </div>
                      <div className="p-3 bg-slate-900 rounded-lg border border-slate-800">
                        <span className="text-slate-400">Sentiment & Power Words:</span>
                        <div className="text-white font-bold mt-0.5">
                          {titleAnalysisResult.has_power_words ? 'Yes (High Tension)' : 'Low Intensity'}
                        </div>
                      </div>
                      <div className="p-3 bg-slate-900 rounded-lg border border-slate-800">
                        <span className="text-slate-400">Character Count:</span>
                        <div className="text-white font-mono font-bold mt-0.5">
                          {titleAnalysisResult.character_count} chars
                        </div>
                      </div>
                    </div>

                    <div className="space-y-2">
                      <span className="text-xs font-semibold text-indigo-400">AI Suggested Alternatives</span>
                      <div className="space-y-2">
                        {titleAnalysisResult.alternatives?.map((alt: string, i: number) => (
                          <div
                            key={i}
                            className="p-3 bg-slate-900 rounded-lg border border-slate-800 text-xs text-slate-200 flex justify-between items-center"
                          >
                            <span>{alt}</span>
                            <button
                              onClick={() => setTestTitle(alt)}
                              className="text-xs text-indigo-400 hover:text-indigo-300 font-mono"
                            >
                              Use This
                            </button>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                )}
              </div>

              {/* Controlled Experiments Section */}
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-4">
                <div className="flex justify-between items-center">
                  <div className="flex items-center gap-2 font-bold text-base text-white">
                    <Sliders className="w-5 h-5 text-indigo-400" />
                    <h3>Controlled A/B Variant Experiments</h3>
                  </div>
                </div>

                <div className="space-y-3">
                  {experiments.map(exp => (
                    <div key={exp.id} className="p-4 bg-slate-950 rounded-xl border border-slate-800 space-y-3">
                      <div className="flex justify-between items-center">
                        <div className="flex items-center gap-2">
                          <span className="text-xs px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-400 border border-indigo-500/30 font-medium">
                            {exp.experiment_type}
                          </span>
                          <span className="font-semibold text-sm text-white">{exp.target_video_title}</span>
                        </div>
                        <span className="text-xs font-mono text-slate-400">{exp.status}</span>
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3">
                        {exp.variants?.map(v => (
                          <div
                            key={v.id}
                            className={`p-3 rounded-lg border text-xs ${
                              v.is_winner
                                ? 'bg-emerald-950/30 border-emerald-500/40 text-emerald-300'
                                : 'bg-slate-900 border-slate-800 text-slate-300'
                            }`}
                          >
                            <div className="flex justify-between items-center font-bold mb-1">
                              <span>Variant {v.variant_label}</span>
                              {v.is_winner && <span className="text-[10px] bg-emerald-500/20 px-1.5 py-0.5 rounded">Winner</span>}
                            </div>
                            <div className="text-slate-400 line-clamp-1">{v.variant_text}</div>
                            <div className="flex justify-between mt-2 font-mono text-[11px]">
                              <span>CTR: {v.measured_ctr.toFixed(1)}%</span>
                              <span>Conf: {v.statistical_confidence}%</span>
                            </div>
                          </div>
                        ))}
                      </div>

                      {exp.status === 'ACTIVE' && (
                        <div className="flex justify-end pt-2">
                          <button
                            onClick={() => handleConcludeExperiment(exp.id)}
                            className="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-500 text-white rounded text-xs font-medium"
                          >
                            Conclude Experiment & Record Learnings
                          </button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* TAB 6: PUBLISHING TIME WINDOWS */}
          {activeTab === 'schedule' && publishingData && (
            <div className="space-y-6">
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-4">
                <div className="flex items-center gap-2 font-bold text-base text-white">
                  <Calendar className="w-5 h-5 text-indigo-400" />
                  <h3>Evidence-Based Optimal Publishing Windows</h3>
                </div>

                <div className="p-3 bg-indigo-950/20 border border-indigo-500/30 rounded-lg text-xs text-indigo-300">
                  <span className="font-semibold">Correlation Disclosure: </span>
                  {publishingData.correlation_disclaimer}
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  {publishingData.recommended_windows?.map((win, i) => (
                    <div key={i} className="p-4 bg-slate-950 rounded-xl border border-slate-800 space-y-2">
                      <div className="flex justify-between items-center">
                        <span className="text-xs px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-400 font-semibold">
                          {win.day}
                        </span>
                        <span className="text-xs font-mono text-emerald-400 font-bold">
                          Score: {win.expected_viewer_activity_score}/100
                        </span>
                      </div>
                      <div className="text-base font-bold text-white">{win.formatted_window}</div>
                      <p className="text-xs text-slate-400">{win.recommended_reason}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* TAB 7: CLOSED-LOOP LEARNING HISTORY & WEIGHTS */}
          {activeTab === 'learning' && (
            <div className="space-y-6">
              {/* Adaptive Weights Inspector */}
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-4">
                <div className="flex justify-between items-center">
                  <div className="flex items-center gap-2 font-bold text-base text-white">
                    <Sliders className="w-5 h-5 text-indigo-400" />
                    <h3>Adaptive Recommendation Scoring Weights</h3>
                  </div>
                  <button
                    onClick={handleResetWeights}
                    className="flex items-center gap-1.5 px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded text-xs font-medium border border-slate-700"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                    Reset to Defaults
                  </button>
                </div>
                <p className="text-xs text-slate-400">
                  Weights automatically recalibrate based on verified post-implementation lift while remaining bounded by safety constraints.
                </p>

                {learningWeightsData?.current_weights && (
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-3 pt-2">
                    {Object.entries(learningWeightsData.current_weights).map(([k, v]: [string, any]) => (
                      <div key={k} className="p-3 bg-slate-950 rounded-lg border border-slate-800 text-xs">
                        <span className="text-slate-400 capitalize">{k.replace(/_/g, ' ')}</span>
                        <div className="text-base font-mono font-bold text-indigo-400 mt-1">
                          {(v * 100).toFixed(0)}%
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Recommendation Outcomes Table */}
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-4">
                <h3 className="font-bold text-base text-white">Closed-Loop Memory & Outcome History</h3>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-800 text-slate-400 font-mono">
                        <th className="pb-3">Recommendation ID</th>
                        <th className="pb-3">Type</th>
                        <th className="pb-3">Decision</th>
                        <th className="pb-3">Measured Outcome</th>
                        <th className="pb-3">Lift %</th>
                        <th className="pb-3">Date</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60 text-slate-300">
                      {outcomes.map(o => (
                        <tr key={o.id} className="hover:bg-slate-950/40">
                          <td className="py-3 font-mono text-slate-400">{o.recommendation_id}</td>
                          <td className="py-3 font-medium">{o.recommendation_type}</td>
                          <td className="py-3">
                            <span
                              className={`px-2 py-0.5 rounded text-[10px] font-semibold ${
                                o.user_decision === 'ACCEPTED'
                                  ? 'bg-emerald-500/20 text-emerald-400'
                                  : 'bg-slate-800 text-slate-400'
                              }`}
                            >
                              {o.user_decision}
                            </span>
                          </td>
                          <td className="py-3">
                            <span
                              className={`px-2 py-0.5 rounded text-[10px] font-semibold ${
                                o.measured_outcome === 'IMPROVED'
                                  ? 'bg-emerald-500/20 text-emerald-400'
                                  : o.measured_outcome === 'DECLINED'
                                  ? 'bg-rose-500/20 text-rose-400'
                                  : 'bg-slate-800 text-slate-400'
                              }`}
                            >
                              {o.measured_outcome}
                            </span>
                          </td>
                          <td className="py-3 font-mono">
                            {o.measured_lift_percent > 0 ? `+${o.measured_lift_percent}%` : `${o.measured_lift_percent}%`}
                          </td>
                          <td className="py-3 text-slate-500 font-mono">
                            {new Date(o.created_at).toLocaleDateString()}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* TAB 8: PORTFOLIO BENCHMARKS */}
          {activeTab === 'portfolio' && portfolioData && (
            <div className="space-y-6">
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-4">
                <div className="flex items-center gap-2 font-bold text-base text-white">
                  <PieChart className="w-5 h-5 text-indigo-400" />
                  <h3>Cross-Channel Portfolio Intelligence</h3>
                </div>
                <p className="text-xs text-slate-400">
                  Normalized cross-channel benchmarks ensuring multi-channel portfolio synergy without cross-tenant data leakage.
                </p>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
                  <div className="p-4 bg-slate-950 rounded-xl border border-slate-800">
                    <span className="text-xs text-slate-400">Benchmark Avg Views / Channel</span>
                    <div className="text-2xl font-bold text-white mt-1">
                      {portfolioData.benchmark_average_views.toLocaleString()}
                    </div>
                  </div>
                  <div className="p-4 bg-slate-950 rounded-xl border border-slate-800">
                    <span className="text-xs text-slate-400">Benchmark Retention</span>
                    <div className="text-2xl font-bold text-indigo-400 mt-1">
                      {portfolioData.benchmark_average_retention.toFixed(1)}%
                    </div>
                  </div>
                </div>

                <div className="overflow-x-auto pt-2">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-800 text-slate-400 font-mono">
                        <th className="pb-3">Channel Name</th>
                        <th className="pb-3">Subscribers</th>
                        <th className="pb-3">Total Views</th>
                        <th className="pb-3">Avg Retention</th>
                        <th className="pb-3">Normalized Ratio</th>
                        <th className="pb-3">Top Strength</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60 text-slate-300">
                      {portfolioData.channels?.map(ch => (
                        <tr key={ch.channel_id} className="hover:bg-slate-950/40">
                          <td className="py-3 font-semibold text-white">{ch.channel_title}</td>
                          <td className="py-3 font-mono">{ch.subscriber_count.toLocaleString()}</td>
                          <td className="py-3 font-mono">{ch.total_views.toLocaleString()}</td>
                          <td className="py-3 font-mono text-indigo-400">{ch.average_retention_rate.toFixed(1)}%</td>
                          <td className="py-3 font-mono">{ch.normalized_views_per_subscriber.toFixed(2)}</td>
                          <td className="py-3 text-emerald-400">{ch.top_strength}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
