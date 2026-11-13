import React from 'react';
import { Youtube, CheckCircle2, AlertTriangle, Shield, ExternalLink } from 'lucide-react';
import { YouTubeChannel } from '@/lib/types';

interface ChannelCardProps {
  channel: YouTubeChannel;
}

export default function ChannelCard({ channel }: ChannelCardProps) {
  const isHealthy = channel.sync_status === 'CONNECTED';

  return (
    <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 hover:border-slate-700 transition-all flex flex-col justify-between">
      <div>
        <div className="flex items-start justify-between">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 rounded-full bg-slate-800 border border-slate-700 flex items-center justify-center shrink-0 overflow-hidden">
              {channel.thumbnail_url ? (
                <img src={channel.thumbnail_url} alt={channel.title} className="w-full h-full object-cover" />
              ) : (
                <Youtube className="w-5 h-5 text-red-500" />
              )}
            </div>
            <div>
              <h3 className="font-semibold text-white text-sm leading-tight flex items-center gap-1.5">
                {channel.title}
                {isHealthy && <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />}
              </h3>
              <p className="text-xs text-slate-400 font-mono mt-0.5">{channel.handle || channel.channel_id}</p>
            </div>
          </div>

          <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full border ${
            isHealthy
              ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
              : 'bg-amber-500/10 text-amber-400 border-amber-500/20'
          }`}>
            {channel.sync_status}
          </span>
        </div>

        <p className="text-xs text-slate-300 mt-3 line-clamp-2">
          {channel.description || 'No description provided.'}
        </p>

        <div className="grid grid-cols-3 gap-2 mt-4 pt-3 border-t border-slate-800/80 text-center">
          <div>
            <div className="text-[10px] text-slate-400">Subscribers</div>
            <div className="text-xs font-semibold text-white font-mono">{channel.subscriber_count.toLocaleString()}</div>
          </div>
          <div>
            <div className="text-[10px] text-slate-400">Videos</div>
            <div className="text-xs font-semibold text-white font-mono">{channel.video_count.toLocaleString()}</div>
          </div>
          <div>
            <div className="text-[10px] text-slate-400">Total Views</div>
            <div className="text-xs font-semibold text-white font-mono">{channel.view_count.toLocaleString()}</div>
          </div>
        </div>
      </div>

      <div className="mt-4 pt-3 border-t border-slate-800 flex items-center justify-between text-xs">
        <span className="flex items-center text-slate-400 gap-1 text-[11px]">
          <Shield className="w-3 h-3 text-red-400" />
          Human Sign-Off Required
        </span>
        <span className="text-[11px] text-slate-400 font-medium">
          Org: <strong className="text-slate-300">{channel.organization_name || 'Primary'}</strong>
        </span>
      </div>
    </div>
  );
}

