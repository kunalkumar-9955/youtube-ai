import React from 'react';
import { ShieldCheck, AlertCircle, ArrowRight } from 'lucide-react';
import Link from 'next/link';

interface ApprovalBannerProps {
  pendingCount?: number;
}

export default function ApprovalBanner({ pendingCount = 0 }: ApprovalBannerProps) {
  return (
    <div className="bg-gradient-to-r from-red-950/50 via-slate-900 to-slate-900 border border-red-500/30 rounded-xl p-5 mb-6 relative overflow-hidden">
      <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div className="flex items-start space-x-3.5">
          <div className="p-2.5 rounded-lg bg-red-600/20 text-red-400 border border-red-500/30 shrink-0">
            <ShieldCheck className="w-6 h-6" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-base font-semibold text-white">
                Mandatory Human-in-the-Loop Protocol
              </h2>
              <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
                ACTIVE
              </span>
            </div>
            <p className="text-xs text-slate-300 mt-1 max-w-2xl leading-relaxed">
              Every video concept, AI-generated script, synthetic voiceover, generated thumbnail, and metadata 
              must be explicitly reviewed and signed off by an authorized human creator before any publish API call is unlocked.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3 shrink-0">
          <div className="text-right hidden sm:block">
            <div className="text-xs text-slate-400">Review Queue</div>
            <div className="text-lg font-bold text-white font-mono">{pendingCount} Pending</div>
          </div>
          <Link
            href="/approvals"
            className="flex items-center space-x-2 px-4 py-2 rounded-lg bg-red-600 hover:bg-red-500 text-white text-xs font-semibold shadow-md transition-colors"
          >
            <span>Review Queue</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>
      </div>
    </div>
  );
}

