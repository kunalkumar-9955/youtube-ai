import React from 'react';
import Header from '@/components/layout/Header';
import ChannelCard from '@/components/dashboard/ChannelCard';
import { getChannels, getSystemHealth } from '@/lib/api';
import { Youtube, Plus, Shield } from 'lucide-react';
import Link from 'next/link';

export const revalidate = 0;

export default async function ChannelsPage() {
  const [health, channels] = await Promise.all([
    getSystemHealth(),
    getChannels(),
  ]);

  return (
    <div className="flex-1 flex flex-col bg-slate-950 min-h-screen">
      <Header isBackendHealthy={health.status === 'healthy'} />

      <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-6">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold text-white flex items-center gap-2">
              <Youtube className="w-6 h-6 text-red-500" />
              YouTube Channel Management
            </h1>
            <p className="text-xs text-slate-400 mt-1">
              Configure channel metadata, OAuth credentials, and safety policies.
            </p>
          </div>
        </div>

        <div className="bg-slate-900/60 border border-slate-800 rounded-xl p-4 flex items-center space-x-3 text-xs text-slate-300">
          <Shield className="w-5 h-5 text-emerald-400 shrink-0" />
          <span>
            Every connected channel operates under strict tenant-level isolation with the <strong>Human Approval Required</strong> flag locked on by default.
          </span>
        </div>

        {channels.length > 0 ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {channels.map((channel) => (
              <ChannelCard key={channel.id} channel={channel} />
            ))}
          </div>
        ) : (
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-8 text-center">
            <p className="text-sm text-slate-300">No YouTube channels currently registered.</p>
            <p className="text-xs text-slate-500 mt-1">Channels registered via backend REST API will populate here automatically.</p>
          </div>
        )}
      </main>
    </div>
  );
}

