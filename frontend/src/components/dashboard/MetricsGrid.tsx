import React from 'react';
import { Youtube, Layers, ShieldCheck, Cpu } from 'lucide-react';
import { SystemOverview } from '@/lib/types';

interface MetricsGridProps {
  overview: SystemOverview;
}

export default function MetricsGrid({ overview }: MetricsGridProps) {
  const stats = [
    {
      title: 'Connected Channels',
      value: overview.summary.total_channels,
      subtitle: `${overview.summary.active_channels} active & synced`,
      icon: Youtube,
      color: 'text-red-400',
      bgColor: 'bg-red-500/10',
      borderColor: 'border-red-500/20',
    },
    {
      title: 'Tenant Workspaces',
      value: overview.summary.total_organizations,
      subtitle: 'Isolated multi-tenant boundaries',
      icon: Layers,
      color: 'text-blue-400',
      bgColor: 'bg-blue-500/10',
      borderColor: 'border-blue-500/20',
    },
    {
      title: 'Pending Approvals',
      value: overview.summary.pending_approvals,
      subtitle: 'Human verification required',
      icon: ShieldCheck,
      color: 'text-emerald-400',
      bgColor: 'bg-emerald-500/10',
      borderColor: 'border-emerald-500/20',
    },
    {
      title: 'AI Engine (Local)',
      value: '₹0 / Free',
      subtitle: 'Ollama + RTX 4050 6GB VRAM',
      icon: Cpu,
      color: 'text-purple-400',
      bgColor: 'bg-purple-500/10',
      borderColor: 'border-purple-500/20',
    },
  ];

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
      {stats.map((stat) => {
        const Icon = stat.icon;
        return (
          <div
            key={stat.title}
            className="bg-slate-900 border border-slate-800 rounded-xl p-4 flex flex-col justify-between hover:border-slate-700 transition-colors"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-400">{stat.title}</span>
              <div className={`p-2 rounded-lg ${stat.bgColor} ${stat.borderColor} border`}>
                <Icon className={`w-4 h-4 ${stat.color}`} />
              </div>
            </div>
            <div className="mt-3">
              <div className="text-2xl font-bold text-white tracking-tight font-mono">{stat.value}</div>
              <p className="text-[11px] text-slate-400 mt-1">{stat.subtitle}</p>
            </div>
          </div>
        );
      })}
    </div>
  );
}

