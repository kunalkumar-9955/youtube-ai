import React from 'react';
import Header from '@/components/layout/Header';
import ApprovalBanner from '@/components/dashboard/ApprovalBanner';
import MetricsGrid from '@/components/dashboard/MetricsGrid';
import ChannelCard from '@/components/dashboard/ChannelCard';
import SystemHealthCard from '@/components/dashboard/SystemHealthCard';
import { getSystemHealth, getSystemOverview, getChannels } from '@/lib/api';
import { Youtube, Plus, AlertCircle, Sparkles } from 'lucide-react';
import Link from 'next/link';

// TubePilot AI Dashboard Page
export const revalidate = 0; // Fresh render on every request

export default async function DashboardPage() {
  const [health, overview, channels] = await Promise.all([
    getSystemHealth(),
    getSystemOverview(),
    getChannels(),
  ]);

  const isBackendHealthy = health.status === 'healthy';

  return (
    <div className="flex-1 flex flex-col bg-slate-950 min-h-screen">
      <Header isBackendHealthy={isBackendHealthy} />

      <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-6">
        {/* Mandatory Human Approval Policy Banner */}
        <ApprovalBanner pendingCount={overview.summary.pending_approvals} />

        {/* Executive Metrics Grid */}
        <MetricsGrid overview={overview} />

        {/* YouTube Channels Management Section */}
        <div>
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-base font-semibold text-white flex items-center gap-2">
                <Youtube className="w-5 h-5 text-red-500" />
                Managed YouTube Channels
              </h2>
              <p className="text-xs text-slate-400 mt-0.5">
                Multi-channel workspaces with tenant-level isolation and independent approval workflows.
              </p>
            </div>

            <Link
              href="/channels"
              className="inline-flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-red-600 hover:bg-red-500 text-white text-xs font-semibold shadow transition-colors"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Connect Channel</span>
            </Link>
          </div>

          {channels.length > 0 ? (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {channels.map((channel) => (
                <ChannelCard key={channel.id} channel={channel} />
              ))}
            </div>
          ) : (
            <div className="bg-slate-900/60 border border-dashed border-slate-800 rounded-xl p-8 text-center">
              <div className="w-12 h-12 rounded-full bg-slate-800 text-slate-400 flex items-center justify-center mx-auto mb-3">
                <Youtube className="w-6 h-6" />
              </div>
              <h3 className="text-sm font-semibold text-white">No channels connected yet</h3>
              <p className="text-xs text-slate-400 mt-1 max-w-md mx-auto">
                Connect your YouTube channel using Google OAuth or YouTube channel ID to enable autonomous trend analysis, script synthesis, and thumbnail generation.
              </p>
              <div className="mt-4 flex items-center justify-center gap-3">
                <Link
                  href="/channels"
                  className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium transition-colors"
                >
                  Manage Channels
                </Link>
              </div>
            </div>
          )}
        </div>

        {/* System Health & Hardware Specifications */}
        <SystemHealthCard health={health} />
      </main>
    </div>
  );
}

