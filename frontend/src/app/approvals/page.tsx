import React from 'react';
import Header from '@/components/layout/Header';
import { getSystemHealth } from '@/lib/api';
import { ShieldCheck, CheckCircle2, AlertCircle } from 'lucide-react';

export default async function ApprovalsPage() {
  const health = await getSystemHealth();

  return (
    <div className="flex-1 flex flex-col bg-slate-950 min-h-screen">
      <Header isBackendHealthy={health.status === 'healthy'} />

      <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-6">
        <div>
          <h1 className="text-xl font-bold text-white flex items-center gap-2">
            <ShieldCheck className="w-6 h-6 text-emerald-400" />
            Human-in-the-Loop Approval Queue
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Mandatory gatekeeper: Automated publishing is blocked until verified by an authorized human reviewer.
          </p>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-8 text-center">
          <div className="w-12 h-12 rounded-full bg-emerald-500/10 text-emerald-400 flex items-center justify-center mx-auto mb-3 border border-emerald-500/20">
            <CheckCircle2 className="w-6 h-6" />
          </div>
          <h2 className="text-base font-semibold text-white">Review Queue is Clear</h2>
          <p className="text-xs text-slate-400 mt-1 max-w-md mx-auto">
            No video packages are currently waiting for sign-off. As AI pipelines generate scripts, audio, and video cuts, pending drafts will appear here for one-click verification or revision notes.
          </p>
        </div>
      </main>
    </div>
  );
}

