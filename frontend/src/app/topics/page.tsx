'use client';

import React, { useState, useEffect } from 'react';
import { 
  Sparkles, 
  Film, 
  Flame, 
  Clock, 
  Users, 
  RefreshCw, 
  ArrowRight,
  Filter,
  CheckCircle2
} from 'lucide-react';
import Link from 'next/link';
import { getContentIdeas } from '@/lib/api';
import { ContentIdea } from '@/lib/types';

export default function TopicsPage() {
  const [ideas, setIdeas] = useState<ContentIdea[]>([]);
  const [loading, setLoading] = useState(true);
  const [filterFormat, setFilterFormat] = useState<'ALL' | 'SHORTS' | 'LONG_FORM'>('ALL');

  const fetchIdeas = async () => {
    try {
      setLoading(true);
      const data = await getContentIdeas();
      setIdeas(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchIdeas();
  }, []);

  const filteredIdeas = ideas.filter((idea) => {
    if (filterFormat === 'ALL') return true;
    return idea.format === filterFormat;
  });

  return (
    <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2.5">
            <Sparkles className="w-7 h-7 text-red-500" />
            Topic Discovery & Content Angles
          </h1>
          <p className="text-slate-400 text-sm mt-1">
            Synthesized by the Topic Discovery & Strategy Agents with tailored hooks, viewer profiles, and format blueprints.
          </p>
        </div>

        <div className="flex items-center gap-3">
          {/* Format Filter */}
          <div className="flex rounded-lg bg-slate-900 border border-slate-800 p-1 text-xs">
            <button
              onClick={() => setFilterFormat('ALL')}
              className={`px-3 py-1.5 rounded-md font-medium transition ${
                filterFormat === 'ALL'
                  ? 'bg-red-600 text-white'
                  : 'text-slate-400 hover:text-white'
              }`}
            >
              All ({ideas.length})
            </button>
            <button
              onClick={() => setFilterFormat('SHORTS')}
              className={`px-3 py-1.5 rounded-md font-medium transition ${
                filterFormat === 'SHORTS'
                  ? 'bg-red-600 text-white'
                  : 'text-slate-400 hover:text-white'
              }`}
            >
              Shorts (&lt;60s)
            </button>
            <button
              onClick={() => setFilterFormat('LONG_FORM')}
              className={`px-3 py-1.5 rounded-md font-medium transition ${
                filterFormat === 'LONG_FORM'
                  ? 'bg-red-600 text-white'
                  : 'text-slate-400 hover:text-white'
              }`}
            >
              Long-form
            </button>
          </div>

          <button
            onClick={fetchIdeas}
            disabled={loading}
            className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* Ideas Grid */}
      {loading ? (
        <div className="py-16 text-center text-slate-500 text-sm">
          <RefreshCw className="w-6 h-6 animate-spin mx-auto mb-2 text-slate-400" />
          Loading content angles...
        </div>
      ) : filteredIdeas.length === 0 ? (
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-10 text-center text-slate-400">
          <Sparkles className="w-10 h-10 mx-auto mb-3 text-slate-600" />
          <p className="text-sm font-medium">No content ideas found matching your filter.</p>
          <p className="text-xs text-slate-500 mt-1">
            Run a research topic in the Research Studio to discover high-CTR angles.
          </p>
          <Link
            href="/research"
            className="mt-4 inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-red-600 hover:bg-red-500 text-white text-xs font-medium transition"
          >
            Go to Research Studio
          </Link>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {filteredIdeas.map((idea) => (
            <div
              key={idea.id}
              className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm flex flex-col justify-between hover:border-slate-700 transition"
            >
              <div className="space-y-4">
                {/* Format & Badge Header */}
                <div className="flex items-center justify-between">
                  <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-semibold ${
                    idea.format === 'SHORTS'
                      ? 'bg-amber-500/15 text-amber-400 border border-amber-500/30'
                      : 'bg-blue-500/15 text-blue-400 border border-blue-500/30'
                  }`}>
                    {idea.format === 'SHORTS' ? <Flame className="w-3.5 h-3.5" /> : <Film className="w-3.5 h-3.5" />}
                    {idea.format === 'SHORTS' ? 'Shorts (<60s)' : 'Long-form Video'}
                  </span>
                  <div className="flex items-center gap-1 text-xs text-slate-400">
                    <Clock className="w-3.5 h-3.5" />
                    <span>{idea.estimated_duration_sec}s</span>
                  </div>
                </div>

                {/* Title */}
                <h3 className="text-base font-semibold text-white leading-snug">
                  {idea.title}
                </h3>

                {/* Hook Box */}
                <div className="bg-slate-950 border border-slate-800/80 rounded-lg p-3">
                  <span className="text-[10px] font-mono uppercase tracking-wider text-red-400 font-semibold block mb-1">
                    Opening Hook (0-5s)
                  </span>
                  <p className="text-xs text-slate-300 italic">
                    &ldquo;{idea.hook}&rdquo;
                  </p>
                </div>

                {/* Metadata */}
                <div className="space-y-2 text-xs text-slate-400 pt-1">
                  <div className="flex items-start gap-2">
                    <Users className="w-3.5 h-3.5 text-slate-500 shrink-0 mt-0.5" />
                    <span><strong className="text-slate-300">Audience:</strong> {idea.audience_profile}</span>
                  </div>
                  <div className="text-slate-400 line-clamp-2">
                    <strong className="text-slate-300">Angle:</strong> {idea.content_angle}
                  </div>
                </div>
              </div>

              {/* Footer Actions */}
              <div className="mt-5 pt-4 border-t border-slate-800/80 flex items-center justify-between">
                <span className="text-[11px] text-slate-500 font-mono">
                  {idea.rationale ? `${idea.rationale.substring(0, 32)}...` : 'AI Ranked'}
                </span>

                <Link
                  href="/scripts"
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium transition"
                >
                  <span>Open in Script Studio</span>
                  <ArrowRight className="w-3 h-3" />
                </Link>
              </div>
            </div>
          ))}
        </div>
      )}
    </main>
  );
}
