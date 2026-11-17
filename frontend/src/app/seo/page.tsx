'use client';

import React, { useState, useEffect } from 'react';
import Header from '@/components/layout/Header';
import { getSEOStatus, generateSEOPackage, analyzeCompetitor } from '@/lib/api';
import { 
  Sparkles, 
  Search, 
  Target, 
  Copy, 
  Check, 
  AlertTriangle, 
  FileText, 
  Tags, 
  TrendingUp, 
  ShieldCheck,
  Globe2,
  Tv
} from 'lucide-react';

export default function SEOStudioPage() {
  const [topic, setTopic] = useState('Autonomous AI Agents with Python & Celery');
  const [language, setLanguage] = useState<'en' | 'hi' | 'hinglish'>('en');
  const [videoFormat, setVideoFormat] = useState<'LONG_FORM' | 'SHORTS'>('LONG_FORM');
  const [category, setCategory] = useState('Technology');
  const [loading, setLoading] = useState(false);
  const [copiedSection, setCopiedSection] = useState<string | null>(null);

  const [seoResult, setSeoResult] = useState<any>(null);
  const [statusData, setStatusData] = useState<any>(null);

  // Competitor state
  const [competitorUrl, setCompetitorUrl] = useState('https://www.youtube.com/watch?v=dQw4w9WgXcQ');
  const [competitorLoading, setCompetitorLoading] = useState(false);
  const [competitorResult, setCompetitorResult] = useState<any>(null);
  const [activeTab, setActiveTab] = useState<'generator' | 'competitor'>('generator');

  useEffect(() => {
    getSEOStatus().then(setStatusData).catch(() => {});
  }, []);

  const handleGenerate = async () => {
    if (!topic.trim()) return;
    setLoading(true);
    try {
      const res = await generateSEOPackage({
        topic,
        language,
        video_format: videoFormat,
        category,
      });
      setSeoResult(res);
    } catch (err: any) {
      alert(err.message || 'Failed to generate SEO package');
    } finally {
      setLoading(false);
    }
  };

  const handleAnalyzeCompetitor = async () => {
    if (!competitorUrl.trim()) return;
    setCompetitorLoading(true);
    try {
      const res = await analyzeCompetitor(competitorUrl);
      setCompetitorResult(res);
    } catch (err: any) {
      alert(err.message || 'Failed to analyze competitor metadata');
    } finally {
      setCompetitorLoading(false);
    }
  };

  const copyToClipboard = (text: string, sectionKey: string) => {
    navigator.clipboard.writeText(text);
    setCopiedSection(sectionKey);
    setTimeout(() => setCopiedSection(null), 2000);
  };

  return (
    <div className="flex-1 flex flex-col bg-slate-950 min-h-screen text-slate-100">
      <Header isBackendHealthy={true} />

      <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-8">
        {/* Page Title & Status Banner */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-6">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2.5">
              <Sparkles className="w-6 h-6 text-amber-400" />
              YouTube SEO Intelligence Engine
            </h1>
            <p className="text-xs text-slate-400 mt-1">
              Multi-lingual keyword optimization, search-intent title synthesis, and transparent quality evaluation.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-[11px] font-mono px-2.5 py-1 rounded-md bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 flex items-center gap-1.5">
              <ShieldCheck className="w-3.5 h-3.5" />
              100% Free / Local AI
            </span>
            <span className="text-[11px] font-mono px-2.5 py-1 rounded-md bg-blue-500/10 text-blue-400 border border-blue-500/20">
              API: {statusData?.youtube_api_status || 'READY'}
            </span>
          </div>
        </div>

        {/* Tab Controls */}
        <div className="flex border-b border-slate-800 space-x-6 text-sm font-medium">
          <button
            onClick={() => setActiveTab('generator')}
            className={`pb-3 flex items-center gap-2 border-b-2 transition-colors ${
              activeTab === 'generator'
                ? 'border-red-500 text-red-400'
                : 'border-transparent text-slate-400 hover:text-slate-200'
            }`}
          >
            <Target className="w-4 h-4" />
            SEO Generator & Scoring
          </button>
          <button
            onClick={() => setActiveTab('competitor')}
            className={`pb-3 flex items-center gap-2 border-b-2 transition-colors ${
              activeTab === 'competitor'
                ? 'border-red-500 text-red-400'
                : 'border-transparent text-slate-400 hover:text-slate-200'
            }`}
          >
            <Search className="w-4 h-4" />
            Public Competitor Research
          </button>
        </div>

        {activeTab === 'generator' ? (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
            {/* Input Form Column (5 Cols) */}
            <div className="lg:col-span-5 space-y-6">
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
                <h2 className="text-sm font-semibold text-white flex items-center gap-2">
                  <Target className="w-4 h-4 text-red-400" />
                  Target Topic & Parameters
                </h2>

                <div>
                  <label className="text-xs font-medium text-slate-300 block mb-1.5">Video Topic / Working Title</label>
                  <input
                    type="text"
                    value={topic}
                    onChange={(e) => setTopic(e.target.value)}
                    placeholder="e.g. Next.js 15 Full Tutorial for Beginners"
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-red-500"
                  />
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="text-xs font-medium text-slate-300 block mb-1.5 flex items-center gap-1.5">
                      <Globe2 className="w-3.5 h-3.5 text-blue-400" /> Language
                    </label>
                    <select
                      value={language}
                      onChange={(e: any) => setLanguage(e.target.value)}
                      className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-red-500"
                    >
                      <option value="en">English (Global)</option>
                      <option value="hi">Hindi (हिंदी)</option>
                      <option value="hinglish">Hinglish (Hybrid)</option>
                    </select>
                  </div>

                  <div>
                    <label className="text-xs font-medium text-slate-300 block mb-1.5 flex items-center gap-1.5">
                      <Tv className="w-3.5 h-3.5 text-purple-400" /> Format
                    </label>
                    <select
                      value={videoFormat}
                      onChange={(e: any) => setVideoFormat(e.target.value)}
                      className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-red-500"
                    >
                      <option value="LONG_FORM">Long-form (16:9)</option>
                      <option value="SHORTS">Shorts (9:16)</option>
                    </select>
                  </div>
                </div>

                <div>
                  <label className="text-xs font-medium text-slate-300 block mb-1.5">Category</label>
                  <input
                    type="text"
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-red-500"
                  />
                </div>

                <button
                  onClick={handleGenerate}
                  disabled={loading}
                  className="w-full bg-red-600 hover:bg-red-500 disabled:opacity-50 text-white font-medium py-2.5 rounded-lg text-sm transition-colors flex items-center justify-center gap-2 shadow-lg shadow-red-950/50"
                >
                  <Sparkles className="w-4 h-4" />
                  {loading ? 'Synthesizing SEO Package...' : 'Generate SEO Package'}
                </button>
              </div>

              {/* Quality Score Breakdown Card */}
              {seoResult && (
                <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                      <TrendingUp className="w-4 h-4 text-emerald-400" />
                      SEO Quality Score
                    </h3>
                    <div className="flex items-baseline gap-1">
                      <span className={`text-2xl font-bold ${
                        seoResult.seo_score >= 80 ? 'text-emerald-400' :
                        seoResult.seo_score >= 60 ? 'text-amber-400' : 'text-red-400'
                      }`}>
                        {seoResult.seo_score}
                      </span>
                      <span className="text-xs text-slate-500">/100</span>
                    </div>
                  </div>

                  <p className="text-[11px] text-slate-400 font-mono italic">
                    {seoResult.disclaimer}
                  </p>

                  <div className="space-y-2 text-xs">
                    {Object.entries(seoResult.score_breakdown || {}).map(([key, val]: any) => (
                      <div key={key} className="flex justify-between items-center py-1 border-b border-slate-800/60">
                        <span className="text-slate-300 capitalize">{key.replace('_score', '').replace('_', ' ')}</span>
                        <span className="font-mono text-emerald-400">{val.score}/{val.max}</span>
                      </div>
                    ))}
                  </div>

                  {seoResult.suggestions && seoResult.suggestions.length > 0 && (
                    <div className="pt-2 border-t border-slate-800 space-y-1.5">
                      <span className="text-[11px] font-semibold text-slate-300 uppercase tracking-wider">Optimization Tips:</span>
                      {seoResult.suggestions.map((s: string, idx: number) => (
                        <p key={idx} className="text-xs text-slate-400 flex items-start gap-1.5">
                          <span className="text-amber-400 mt-0.5">•</span> {s}
                        </p>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Output Column (7 Cols) */}
            <div className="lg:col-span-7 space-y-6">
              {seoResult ? (
                <>
                  {/* Title Suggestions */}
                  <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
                    <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                      <FileText className="w-4 h-4 text-blue-400" />
                      Title Suggestions ({seoResult.title_suggestions?.length || 0})
                    </h3>

                    <div className="space-y-3">
                      {seoResult.title_suggestions?.map((item: any, i: number) => (
                        <div
                          key={i}
                          className="bg-slate-950 border border-slate-800/80 rounded-lg p-3.5 hover:border-slate-700 transition-colors"
                        >
                          <div className="flex items-start justify-between gap-3">
                            <span className="text-sm font-medium text-white">{item.title}</span>
                            <button
                              onClick={() => copyToClipboard(item.title, `title-${i}`)}
                              className="text-slate-400 hover:text-slate-200 p-1"
                              title="Copy title"
                            >
                              {copiedSection === `title-${i}` ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                            </button>
                          </div>

                          <div className="flex flex-wrap items-center gap-2 mt-2 pt-2 border-t border-slate-900 text-[11px]">
                            <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300 font-mono">
                              {item.char_count} chars
                            </span>
                            <span className="px-2 py-0.5 rounded bg-blue-500/10 text-blue-400 border border-blue-500/20 font-mono">
                              {item.intent}
                            </span>
                            {item.warnings?.map((w: string, wIdx: number) => (
                              <span key={wIdx} className="text-amber-400/90 flex items-center gap-1">
                                <AlertTriangle className="w-3 h-3" /> {w}
                              </span>
                            ))}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Description Box */}
                  <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
                    <div className="flex items-center justify-between">
                      <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                        <FileText className="w-4 h-4 text-emerald-400" />
                        Generated YouTube Description
                      </h3>
                      <button
                        onClick={() => copyToClipboard(seoResult.description, 'desc')}
                        className="text-xs text-slate-300 hover:text-white flex items-center gap-1.5 px-2.5 py-1 rounded bg-slate-800"
                      >
                        {copiedSection === 'desc' ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                        {copiedSection === 'desc' ? 'Copied' : 'Copy Description'}
                      </button>
                    </div>

                    <textarea
                      readOnly
                      rows={8}
                      value={seoResult.description}
                      className="w-full bg-slate-950 border border-slate-800 rounded-lg p-3 text-xs text-slate-200 font-mono leading-relaxed"
                    />
                  </div>

                  {/* Tags & Hashtags */}
                  <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
                    <div className="flex items-center justify-between">
                      <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                        <Tags className="w-4 h-4 text-purple-400" />
                        Tags & Hashtags
                      </h3>
                      <button
                        onClick={() => copyToClipboard(seoResult.tags?.join(', '), 'tags')}
                        className="text-xs text-slate-300 hover:text-white flex items-center gap-1 px-2 py-1 rounded bg-slate-800"
                      >
                        {copiedSection === 'tags' ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                        Copy Tags CSV
                      </button>
                    </div>

                    <div className="flex flex-wrap gap-1.5">
                      {seoResult.tags?.map((tag: string, idx: number) => (
                        <span key={idx} className="text-xs px-2.5 py-1 rounded-full bg-slate-950 border border-slate-800 text-slate-300">
                          {tag}
                        </span>
                      ))}
                    </div>

                    <div className="pt-2 border-t border-slate-800 flex flex-wrap gap-2">
                      {seoResult.hashtags?.map((ht: string, idx: number) => (
                        <span key={idx} className="text-xs font-mono font-medium text-blue-400">
                          {ht}
                        </span>
                      ))}
                    </div>
                  </div>
                </>
              ) : (
                <div className="bg-slate-900 border border-slate-800 rounded-xl p-12 text-center text-slate-400 space-y-3">
                  <Target className="w-10 h-10 text-slate-600 mx-auto" />
                  <p className="text-sm font-medium text-slate-300">No SEO Package Generated Yet</p>
                  <p className="text-xs text-slate-500 max-w-sm mx-auto">
                    Configure your video topic and target language on the left to synthesize search-intent titles, descriptions, and tag recommendations.
                  </p>
                </div>
              )}
            </div>
          </div>
        ) : (
          /* Public Competitor Benchmark Tab */
          <div className="space-y-6">
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-4 max-w-3xl">
              <h2 className="text-base font-semibold text-white flex items-center gap-2">
                <Search className="w-5 h-5 text-red-400" />
                Analyze Public Competitor Video
              </h2>
              <p className="text-xs text-slate-400">
                Inspect public title patterns, chapter layout, and public engagement numbers via permitted YouTube APIs.
              </p>

              <div className="flex gap-3">
                <input
                  type="text"
                  value={competitorUrl}
                  onChange={(e) => setCompetitorUrl(e.target.value)}
                  placeholder="Paste YouTube Video URL or Video ID (e.g. dQw4w9WgXcQ)"
                  className="flex-1 bg-slate-950 border border-slate-800 rounded-lg px-3.5 py-2.5 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-red-500"
                />
                <button
                  onClick={handleAnalyzeCompetitor}
                  disabled={competitorLoading}
                  className="bg-slate-800 hover:bg-slate-700 text-white px-5 py-2.5 rounded-lg text-sm font-medium transition-colors"
                >
                  {competitorLoading ? 'Analyzing...' : 'Analyze Video'}
                </button>
              </div>
            </div>

            {competitorResult && (
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-4 max-w-4xl">
                <div className="flex justify-between items-start gap-4">
                  <div>
                    <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-blue-500/10 text-blue-400 border border-blue-500/20">
                      Origin: {competitorResult.data_origin}
                    </span>
                    <h3 className="text-base font-bold text-white mt-2">{competitorResult.video_title}</h3>
                    <p className="text-xs text-slate-400 mt-0.5">Channel: {competitorResult.competitor_channel_name}</p>
                  </div>
                  <div className="text-right">
                    <span className="text-xl font-bold text-white font-mono">{competitorResult.view_count?.toLocaleString()}</span>
                    <p className="text-[11px] text-slate-500">Public Views</p>
                  </div>
                </div>

                <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs pt-2 border-t border-slate-800">
                  <div className="p-3 bg-slate-950 rounded-lg border border-slate-800/80">
                    <span className="text-slate-400 block">Title Length</span>
                    <span className="text-sm font-bold text-slate-200">{competitorResult.insights?.title_length || 0} chars</span>
                  </div>
                  <div className="p-3 bg-slate-950 rounded-lg border border-slate-800/80">
                    <span className="text-slate-400 block">Has Chapters</span>
                    <span className="text-sm font-bold text-slate-200">{competitorResult.insights?.has_chapters_in_description ? 'Yes' : 'No'}</span>
                  </div>
                  <div className="p-3 bg-slate-950 rounded-lg border border-slate-800/80">
                    <span className="text-slate-400 block">External Links</span>
                    <span className="text-sm font-bold text-slate-200">{competitorResult.insights?.has_external_links ? 'Yes' : 'No'}</span>
                  </div>
                  <div className="p-3 bg-slate-950 rounded-lg border border-slate-800/80">
                    <span className="text-slate-400 block">Tag Count</span>
                    <span className="text-sm font-bold text-slate-200">{competitorResult.insights?.tag_count || 0}</span>
                  </div>
                </div>

                <div className="text-xs text-slate-400 space-y-1">
                  <span className="font-semibold text-slate-300">Public Description Preview:</span>
                  <p className="bg-slate-950 p-3 rounded-lg border border-slate-800/80 font-mono text-[11px] line-clamp-4">
                    {competitorResult.video_description}
                  </p>
                </div>
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}

