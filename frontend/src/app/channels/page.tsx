'use client';

import React, { useState, useEffect } from 'react';
import Header from '@/components/layout/Header';
import { 
  getChannels, 
  getOAuthStatus, 
  initOAuth, 
  disconnectOAuth, 
  syncChannel, 
  getChannelSnapshots 
} from '@/lib/api';
import { 
  Youtube, 
  ShieldCheck, 
  Link2, 
  Unlink, 
  RefreshCw, 
  BarChart2, 
  Lock, 
  AlertCircle,
  Eye,
  Users,
  Video,
  ExternalLink
} from 'lucide-react';

export default function ChannelsPage() {
  const [channels, setChannels] = useState<any[]>([]);
  const [oauthStatus, setOauthStatus] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [syncingId, setSyncingId] = useState<string | null>(null);
  const [selectedSnapshotChannel, setSelectedSnapshotChannel] = useState<any>(null);
  const [snapshots, setSnapshots] = useState<any[]>([]);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    setLoading(true);
    try {
      const [chData, oData] = await Promise.all([
        getChannels(),
        getOAuthStatus()
      ]);
      setChannels(chData);
      setOauthStatus(oData);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  const handleConnectOAuth = async (channelId: string) => {
    try {
      const currentOrigin = window.location.origin;
      const redirectUri = `${currentOrigin}/channels/oauth/callback`;
      const res = await initOAuth(channelId, redirectUri);
      if (res.authorization_url) {
        window.location.href = res.authorization_url;
      }
    } catch (err: any) {
      alert(err.message || 'OAuth initiation failed');
    }
  };

  const handleDisconnect = async (channelId: string) => {
    if (!confirm('Are you sure you want to disconnect this YouTube channel?')) return;
    try {
      await disconnectOAuth(channelId);
      loadData();
      alert('Channel disconnected successfully.');
    } catch (err: any) {
      alert(err.message || 'Disconnect failed');
    }
  };

  const handleSync = async (channelId: string) => {
    setSyncingId(channelId);
    try {
      await syncChannel(channelId);
      loadData();
      alert('Channel statistics synchronized successfully!');
    } catch (err: any) {
      alert(err.message || 'Sync failed');
    } finally {
      setSyncingId(null);
    }
  };

  const handleViewSnapshots = async (channel: any) => {
    setSelectedSnapshotChannel(channel);
    try {
      const data = await getChannelSnapshots(channel.id);
      setSnapshots(data);
    } catch (err) {
      setSnapshots([]);
    }
  };

  return (
    <div className="flex-1 flex flex-col bg-slate-950 min-h-screen text-slate-100">
      <Header isBackendHealthy={true} />

      <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-6">
        {/* Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800 pb-6">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2.5">
              <Youtube className="w-6 h-6 text-red-500" />
              YouTube Channel Management & OAuth
            </h1>
            <p className="text-xs text-slate-400 mt-1">
              Multi-channel tenant isolation, encrypted OAuth token lifecycle, and automated channel synchronization.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <span className={`text-[11px] font-mono px-2.5 py-1 rounded-md border flex items-center gap-1.5 ${
              oauthStatus?.oauth_configured
                ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
                : 'bg-amber-500/10 text-amber-400 border-amber-500/20'
            }`}>
              <ShieldCheck className="w-3.5 h-3.5" />
              OAuth: {oauthStatus?.oauth_configured ? 'CONFIGURED' : 'UNCONFIGURED (BLOCKED)'}
            </span>
          </div>
        </div>

        {/* OAuth Warning Banner if unconfigured */}
        {!oauthStatus?.oauth_configured && (
          <div className="bg-amber-950/20 border border-amber-500/30 rounded-xl p-4 flex items-start gap-3 text-xs text-amber-200">
            <AlertCircle className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />
            <div>
              <strong className="block text-amber-300 font-semibold mb-0.5">Google OAuth Status: BLOCKED</strong>
              <span>
                To connect live YouTube channels via Google OAuth 2.0, configure <code>GOOGLE_OAUTH_CLIENT_ID</code> and <code>GOOGLE_OAUTH_CLIENT_SECRET</code> in your backend environment. When unconfigured, channels operate in local staging and offline simulation mode.
              </span>
            </div>
          </div>
        )}

        {/* Channel Cards Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {channels.map((channel) => (
            <div
              key={channel.id}
              className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4 hover:border-slate-700 transition-colors"
            >
              {/* Channel Header */}
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-full bg-slate-800 border border-slate-700 flex items-center justify-center shrink-0 overflow-hidden">
                    {channel.thumbnail_url ? (
                      <img src={channel.thumbnail_url} alt={channel.title} className="w-full h-full object-cover" />
                    ) : (
                      <div className="w-full h-full bg-red-600/10 flex items-center justify-center text-red-500 font-bold">
                        {channel.title.charAt(0)}
                      </div>
                    )}
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-white line-clamp-1">{channel.title}</h3>
                    <p className="text-[11px] text-slate-400 font-mono">{channel.handle || channel.channel_id}</p>
                  </div>
                </div>

                <span className={`text-[10px] font-mono px-2 py-0.5 rounded border ${
                  channel.sync_status === 'CONNECTED'
                    ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
                    : 'bg-slate-800 text-slate-400 border-slate-700'
                }`}>
                  {channel.sync_status}
                </span>
              </div>

              {/* Stats Counters */}
              <div className="grid grid-cols-3 gap-2 py-2 border-y border-slate-800/80 text-center text-xs">
                <div>
                  <span className="text-[10px] text-slate-500 block uppercase font-mono">Subscribers</span>
                  <span className="font-bold text-white font-mono">{channel.subscriber_count?.toLocaleString()}</span>
                </div>
                <div>
                  <span className="text-[10px] text-slate-500 block uppercase font-mono">Views</span>
                  <span className="font-bold text-white font-mono">{channel.view_count?.toLocaleString()}</span>
                </div>
                <div>
                  <span className="text-[10px] text-slate-500 block uppercase font-mono">Videos</span>
                  <span className="font-bold text-white font-mono">{channel.video_count?.toLocaleString()}</span>
                </div>
              </div>

              {/* Safety Policy Status */}
              <div className="text-[11px] text-slate-400 flex items-center justify-between">
                <span>Human Approval:</span>
                <span className="text-emerald-400 font-medium font-mono">LOCKED ON</span>
              </div>

              {/* Action Buttons */}
              <div className="flex flex-wrap items-center gap-2 pt-1">
                <button
                  onClick={() => handleSync(channel.id)}
                  disabled={syncingId === channel.id}
                  className="flex-1 bg-slate-800 hover:bg-slate-700 text-white font-medium py-2 rounded-lg text-xs transition-colors flex items-center justify-center gap-1.5"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${syncingId === channel.id ? 'animate-spin' : ''}`} />
                  Sync Stats
                </button>

                <button
                  onClick={() => handleViewSnapshots(channel)}
                  className="bg-slate-800 hover:bg-slate-700 text-slate-300 py-2 px-3 rounded-lg text-xs"
                  title="View Historical Growth Snapshots"
                >
                  <BarChart2 className="w-3.5 h-3.5" />
                </button>

                {channel.sync_status === 'CONNECTED' ? (
                  <button
                    onClick={() => handleDisconnect(channel.id)}
                    className="bg-red-950/40 hover:bg-red-900/60 border border-red-500/30 text-red-300 py-2 px-3 rounded-lg text-xs"
                    title="Disconnect OAuth"
                  >
                    <Unlink className="w-3.5 h-3.5" />
                  </button>
                ) : (
                  <button
                    onClick={() => handleConnectOAuth(channel.id)}
                    className="bg-red-600 hover:bg-red-500 text-white font-medium py-2 px-3 rounded-lg text-xs flex items-center gap-1"
                  >
                    <Link2 className="w-3.5 h-3.5" /> Connect OAuth
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>

        {/* Snapshots Modal */}
        {selectedSnapshotChannel && (
          <div className="fixed inset-0 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4 z-50">
            <div className="bg-slate-900 border border-slate-800 rounded-xl max-w-lg w-full p-6 space-y-4">
              <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                <h3 className="text-sm font-bold text-white flex items-center gap-2">
                  <BarChart2 className="w-4 h-4 text-red-500" />
                  Growth Snapshots: {selectedSnapshotChannel.title}
                </h3>
                <button
                  onClick={() => setSelectedSnapshotChannel(null)}
                  className="text-xs text-slate-400 hover:text-white"
                >
                  Close
                </button>
              </div>

              {snapshots.length > 0 ? (
                <div className="space-y-2 max-h-60 overflow-y-auto">
                  {snapshots.map((s) => (
                    <div key={s.id} className="bg-slate-950 p-3 rounded-lg border border-slate-800 flex justify-between text-xs">
                      <span className="font-mono text-slate-300">{s.snapshot_date}</span>
                      <div className="space-x-4 font-mono text-slate-400">
                        <span>Subs: <strong className="text-white">{s.subscriber_count?.toLocaleString()}</strong></span>
                        <span>Views: <strong className="text-white">{s.view_count?.toLocaleString()}</strong></span>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-500 text-center py-6">No historical snapshots recorded yet. Click &quot;Sync Stats&quot; to log daily snapshots.</p>
              )}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
