'use client';

import React, { useState, useEffect } from 'react';
import { 
  MessageSquare, RefreshCw, Sparkles, ShieldAlert, CheckCircle, 
  XCircle, Send, AlertTriangle, Filter, Search, Edit3
} from 'lucide-react';
import { 
  getCommunityComments, syncCommunityComments, classifyComment, 
  generateCommentReplies, approveReply, rejectReply, postReplyToYouTube, 
  editReplyText, getChannels 
} from '@/lib/api';
import { CommunityComment, ReplyDraft, YouTubeChannel } from '@/lib/types';

export default function CommunityPage() {
  const [channels, setChannels] = useState<YouTubeChannel[]>([]);
  const [selectedChannel, setSelectedChannel] = useState<string>('');
  const [comments, setComments] = useState<CommunityComment[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [syncing, setSyncing] = useState<boolean>(false);
  const [activeFilter, setActiveFilter] = useState<string>('ALL');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [generatingFor, setGeneratingFor] = useState<string | null>(null);
  const [actionMessage, setActionMessage] = useState<string | null>(null);

  useEffect(() => {
    loadChannels();
  }, []);

  useEffect(() => {
    if (selectedChannel) {
      loadComments(selectedChannel);
    }
  }, [selectedChannel, activeFilter]);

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

  async function loadComments(channelId: string) {
    setLoading(true);
    try {
      const params: any = { channel_id: channelId };
      if (activeFilter === 'SPAM') {
        params.spam = true;
      } else if (activeFilter !== 'ALL') {
        params.category = activeFilter;
      }
      if (searchQuery) {
        params.search = searchQuery;
      }
      const data = await getCommunityComments(params);
      setComments(data);
    } finally {
      setLoading(false);
    }
  }

  async function handleSync() {
    if (!selectedChannel) return;
    setSyncing(true);
    setActionMessage(null);
    try {
      const res = await syncCommunityComments(selectedChannel);
      setActionMessage(`Synced ${res.comments_collected || 0} comments (${res.is_synthetic ? 'Offline Simulation' : 'Live YouTube API'})`);
      loadComments(selectedChannel);
    } catch (err: any) {
      setActionMessage(`Sync failed: ${err.message}`);
    } finally {
      setSyncing(false);
    }
  }

  async function handleGenerateReplies(commentId: string) {
    setGeneratingFor(commentId);
    try {
      await generateCommentReplies(commentId);
      loadComments(selectedChannel);
    } catch (err: any) {
      alert(`Reply generation failed: ${err.message}`);
    } finally {
      setGeneratingFor(null);
    }
  }

  async function handleApprove(replyId: string) {
    try {
      await approveReply(replyId, "Approved by community reviewer");
      loadComments(selectedChannel);
    } catch (err: any) {
      alert(err.message);
    }
  }

  async function handleReject(replyId: string) {
    try {
      await rejectReply(replyId, "Rejected by reviewer");
      loadComments(selectedChannel);
    } catch (err: any) {
      alert(err.message);
    }
  }

  async function handlePost(replyId: string) {
    try {
      const res = await postReplyToYouTube(replyId);
      alert(`Reply posted! ID: ${res.reply_id} (${res.is_synthetic ? 'Offline Mode' : 'Live YouTube'})`);
      loadComments(selectedChannel);
    } catch (err: any) {
      alert(`Post failed: ${err.message}`);
    }
  }

  const categoryBadges: Record<string, { bg: string; text: string }> = {
    QUESTION: { bg: 'bg-amber-500/10 text-amber-400 border-amber-500/20', text: 'Question' },
    SUGGESTION: { bg: 'bg-indigo-500/10 text-indigo-400 border-indigo-500/20', text: 'Suggestion' },
    APPRECIATION: { bg: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20', text: 'Appreciation' },
    COMPLAINT: { bg: 'bg-rose-500/10 text-rose-400 border-rose-500/20', text: 'Complaint' },
    SPAM: { bg: 'bg-red-500/10 text-red-400 border-red-500/20', text: 'Spam' },
    POTENTIALLY_HARMFUL: { bg: 'bg-red-500/20 text-red-300 border-red-500/40', text: 'Toxic / Harmful' },
    BUSINESS_INQUIRY: { bg: 'bg-purple-500/10 text-purple-400 border-purple-500/20', text: 'Business / Sponsor' },
    POSITIVE: { bg: 'bg-green-500/10 text-green-400 border-green-500/20', text: 'Positive' },
    NEGATIVE: { bg: 'bg-orange-500/10 text-orange-400 border-orange-500/20', text: 'Negative' },
    NEUTRAL: { bg: 'bg-slate-500/10 text-slate-400 border-slate-500/20', text: 'Neutral' },
  };

  return (
    <div className="p-8 max-w-7xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-6">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <MessageSquare className="w-6 h-6 text-red-500" />
            Community Manager & Smart Reply Studio
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Autonomous viewer comment intelligence, prompt-injection shielding, and human-approved replies.
          </p>
        </div>

        {/* Channel Selector & Actions */}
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

          <button
            onClick={handleSync}
            disabled={syncing || !selectedChannel}
            className="flex items-center gap-2 bg-red-600 hover:bg-red-500 disabled:opacity-50 text-white px-4 py-2 rounded-lg text-sm font-medium transition"
          >
            <RefreshCw className={`w-4 h-4 ${syncing ? 'animate-spin' : ''}`} />
            {syncing ? 'Syncing...' : 'Sync Comments'}
          </button>
        </div>
      </div>

      {actionMessage && (
        <div className="p-3 bg-slate-800 border border-slate-700 rounded-lg text-sm text-slate-300 flex items-center gap-2">
          <CheckCircle className="w-4 h-4 text-emerald-400" />
          {actionMessage}
        </div>
      )}

      {/* Filter Tabs & Search */}
      <div className="flex flex-col md:flex-row items-center justify-between gap-4">
        <div className="flex flex-wrap gap-2">
          {['ALL', 'QUESTION', 'SUGGESTION', 'APPRECIATION', 'COMPLAINT', 'SPAM'].map((filter) => (
            <button
              key={filter}
              onClick={() => setActiveFilter(filter)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
                activeFilter === filter 
                  ? 'bg-slate-800 text-white border-slate-600' 
                  : 'bg-slate-900 text-slate-400 border-slate-800 hover:text-slate-200'
              }`}
            >
              {filter}
            </button>
          ))}
        </div>

        <div className="relative w-full md:w-64">
          <Search className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
          <input
            type="text"
            placeholder="Search comment text..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && selectedChannel && loadComments(selectedChannel)}
            className="w-full bg-slate-900 border border-slate-800 text-slate-200 text-sm rounded-lg pl-9 pr-3 py-1.5 focus:border-slate-600 outline-none"
          />
        </div>
      </div>

      {/* Comment Thread List */}
      {loading ? (
        <div className="py-20 text-center text-slate-500">Loading community comments...</div>
      ) : comments.length === 0 ? (
        <div className="py-20 text-center border border-dashed border-slate-800 rounded-xl">
          <MessageSquare className="w-8 h-8 text-slate-600 mx-auto mb-2" />
          <p className="text-slate-400 font-medium">No comments found matching filter.</p>
          <p className="text-xs text-slate-500 mt-1">Click &quot;Sync Comments&quot; to fetch latest viewer discussions from YouTube.</p>
        </div>
      ) : (
        <div className="space-y-4">
          {comments.map((comment) => {
            const cat = comment.classification?.category || 'NEUTRAL';
            const badge = categoryBadges[cat] || categoryBadges.NEUTRAL;

            return (
              <div key={comment.id} className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
                {/* Comment Header */}
                <div className="flex items-start justify-between gap-4">
                  <div className="flex items-center gap-3">
                    <div className="w-8 h-8 rounded-full bg-slate-800 border border-slate-700 flex items-center justify-center font-bold text-xs text-slate-300">
                      {comment.author_name[0]?.toUpperCase() || 'U'}
                    </div>
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-sm text-white">{comment.author_name}</span>
                        <span className="text-[11px] text-slate-500">
                          {new Date(comment.published_at).toLocaleDateString()}
                        </span>
                      </div>
                      <span className="text-xs text-slate-500">Video: {comment.youtube_video_id}</span>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <span className={`px-2.5 py-1 rounded-full text-xs font-medium border ${badge.bg}`}>
                      {badge.text}
                    </span>
                    {comment.is_spam_detected && (
                      <span className="flex items-center gap-1 px-2 py-0.5 bg-red-500/20 text-red-400 border border-red-500/30 rounded text-xs font-mono">
                        <ShieldAlert className="w-3 h-3" /> Flagged
                      </span>
                    )}
                  </div>
                </div>

                {/* Comment Text */}
                <p className="text-sm text-slate-200 bg-slate-950/40 p-3 rounded-lg border border-slate-800/80">
                  {comment.text}
                </p>

                {/* Classification Explanation */}
                {comment.classification && (
                  <div className="text-xs text-slate-400 flex items-center justify-between">
                    <span>
                      Confidence: {(comment.classification.confidence * 100).toFixed(0)}% — {comment.classification.explanation}
                    </span>
                    <span className="text-slate-500 font-mono">Likes: {comment.like_count}</span>
                  </div>
                )}

                {/* Suggested Reply Drafts */}
                {comment.replies && comment.replies.length > 0 && (
                  <div className="border-t border-slate-800 pt-3 space-y-3">
                    <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">
                      Generated Smart Replies ({comment.replies.length})
                    </span>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                      {comment.replies.map((reply) => (
                        <div 
                          key={reply.id} 
                          className={`p-3 rounded-lg border text-xs space-y-2 ${
                            reply.status === 'APPROVED' 
                              ? 'bg-emerald-950/20 border-emerald-800/50' 
                              : reply.status === 'POSTED'
                              ? 'bg-blue-950/20 border-blue-800/50'
                              : 'bg-slate-950 border-slate-800'
                          }`}
                        >
                          <div className="flex items-center justify-between">
                            <span className="font-semibold text-slate-300">
                              [{reply.tone}] ({reply.language})
                            </span>
                            <span className={`px-1.5 py-0.5 rounded font-mono text-[10px] ${
                              reply.status === 'APPROVED' 
                                ? 'bg-emerald-500/20 text-emerald-400' 
                                : reply.status === 'POSTED'
                                ? 'bg-blue-500/20 text-blue-400'
                                : 'bg-slate-800 text-slate-400'
                            }`}>
                              {reply.status}
                            </span>
                          </div>

                          <p className="text-slate-200">{reply.reply_text}</p>

                          {/* Action Buttons */}
                          <div className="flex items-center gap-2 pt-1 border-t border-slate-800/60">
                            {reply.status === 'PENDING_REVIEW' && (
                              <>
                                <button
                                  onClick={() => handleApprove(reply.id)}
                                  className="flex items-center gap-1 px-2.5 py-1 bg-emerald-600 hover:bg-emerald-500 text-white rounded text-[11px] font-medium"
                                >
                                  <CheckCircle className="w-3 h-3" /> Approve
                                </button>
                                <button
                                  onClick={() => handleReject(reply.id)}
                                  className="flex items-center gap-1 px-2 py-1 bg-slate-800 hover:bg-rose-900/50 text-slate-400 hover:text-rose-300 rounded text-[11px]"
                                >
                                  <XCircle className="w-3 h-3" /> Reject
                                </button>
                              </>
                            )}

                            {reply.status === 'APPROVED' && (
                              <button
                                onClick={() => handlePost(reply.id)}
                                className="flex items-center gap-1 px-3 py-1 bg-blue-600 hover:bg-blue-500 text-white rounded text-[11px] font-medium"
                              >
                                <Send className="w-3 h-3" /> Post to YouTube
                              </button>
                            )}

                            {reply.status === 'POSTED' && (
                              <span className="text-[10px] text-blue-400 flex items-center gap-1">
                                <CheckCircle className="w-3 h-3" /> Published to YouTube
                              </span>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Actions Bar */}
                <div className="flex items-center justify-between border-t border-slate-800/60 pt-3">
                  <span className="text-xs text-slate-500 font-mono">Comment ID: {comment.comment_id}</span>
                  {(!comment.replies || comment.replies.length === 0) && (
                    <button
                      onClick={() => handleGenerateReplies(comment.id)}
                      disabled={generatingFor === comment.id}
                      className="flex items-center gap-1.5 px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-lg text-xs font-medium transition"
                    >
                      <Sparkles className={`w-3.5 h-3.5 text-amber-400 ${generatingFor === comment.id ? 'animate-spin' : ''}`} />
                      {generatingFor === comment.id ? 'Generating...' : 'Generate Smart Replies'}
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

