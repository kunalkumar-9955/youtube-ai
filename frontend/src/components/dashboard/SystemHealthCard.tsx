import React from 'react';
import { Database, Activity, ShieldCheck, Terminal, Cpu } from 'lucide-react';
import { SystemHealth } from '@/lib/types';

interface SystemHealthCardProps {
  health: SystemHealth;
}

export default function SystemHealthCard({ health }: SystemHealthCardProps) {
  const isHealthy = health.status === 'healthy';

  return (
    <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
      <div className="flex items-center justify-between pb-4 border-b border-slate-800">
        <div className="flex items-center space-x-2.5">
          <Activity className="w-4 h-4 text-emerald-400" />
          <h2 className="text-sm font-semibold text-white">System Infrastructure & Policies</h2>
        </div>
        <span className={`text-xs px-2.5 py-0.5 rounded-full font-medium border ${
          isHealthy 
            ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30' 
            : 'bg-amber-500/10 text-amber-400 border-amber-500/30'
        }`}>
          {health.status.toUpperCase()} ({health.latency_ms}ms)
        </span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mt-4">
        {/* Database Status */}
        <div className="bg-slate-950/60 border border-slate-800/80 rounded-lg p-3">
          <div className="flex items-center justify-between text-xs">
            <span className="flex items-center gap-1.5 text-slate-300 font-medium">
              <Database className="w-3.5 h-3.5 text-blue-400" />
              Database Engine
            </span>
            <span className="text-[11px] font-mono text-emerald-400">
              {health.checks.database.status}
            </span>
          </div>
          <div className="mt-2 text-xs text-slate-400 font-mono">
            Engine: <span className="text-slate-200">{health.checks.database.engine}</span>
          </div>
        </div>

        {/* Local AI / Free Mode */}
        <div className="bg-slate-950/60 border border-slate-800/80 rounded-lg p-3">
          <div className="flex items-center justify-between text-xs">
            <span className="flex items-center gap-1.5 text-slate-300 font-medium">
              <Cpu className="w-3.5 h-3.5 text-purple-400" />
              Free-First Mode
            </span>
            <span className="text-[11px] font-mono text-emerald-400">
              {health.checks.policies.free_first_mode ? 'ENFORCED (₹0)' : 'DISABLED'}
            </span>
          </div>
          <div className="mt-2 text-xs text-slate-400 font-mono">
            Provider: <span className="text-slate-200">Local Hardware (Ollama)</span>
          </div>
        </div>

        {/* Human Gatekeeper */}
        <div className="bg-slate-950/60 border border-slate-800/80 rounded-lg p-3">
          <div className="flex items-center justify-between text-xs">
            <span className="flex items-center gap-1.5 text-slate-300 font-medium">
              <ShieldCheck className="w-3.5 h-3.5 text-red-400" />
              Human Gatekeeper
            </span>
            <span className="text-[11px] font-mono text-emerald-400">
              {health.checks.policies.enforce_human_approval ? 'STRICT' : 'BYPASSED'}
            </span>
          </div>
          <div className="mt-2 text-xs text-slate-400 font-mono">
            Direct Auto-Publish: <span className="text-rose-400 font-semibold">BLOCKED</span>
          </div>
        </div>

        {/* Runtime Stack */}
        <div className="bg-slate-950/60 border border-slate-800/80 rounded-lg p-3">
          <div className="flex items-center justify-between text-xs">
            <span className="flex items-center gap-1.5 text-slate-300 font-medium">
              <Terminal className="w-3.5 h-3.5 text-amber-400" />
              Runtime Stack
            </span>
            <span className="text-[11px] font-mono text-slate-300">
              Next.js 15 + Django
            </span>
          </div>
          <div className="mt-2 text-xs text-slate-400 font-mono">
            Python {health.runtime.python} / Django {health.runtime.django}
          </div>
        </div>
      </div>
    </div>
  );
}

