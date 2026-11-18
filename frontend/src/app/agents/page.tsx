'use client';

import React, { useState, useEffect } from 'react';
import { 
  Bot, ShieldAlert, ShieldCheck, AlertOctagon, CheckCircle2, 
  XCircle, RefreshCw, Terminal, Lock
} from 'lucide-react';
import { 
  getAgentPermissions, emergencyStopAgent, getAgentExecutionLogs 
} from '@/lib/api';
import { AgentPermission, AgentExecutionLog } from '@/lib/types';

export default function AgentsPage() {
  const [permissions, setPermissions] = useState<AgentPermission[]>([]);
  const [logs, setLogs] = useState<AgentExecutionLog[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [togglingId, setTogglingId] = useState<string | null>(null);

  useEffect(() => {
    loadAgentData();
  }, []);

  async function loadAgentData() {
    setLoading(true);
    try {
      const [permList, logList] = await Promise.all([
        getAgentPermissions(),
        getAgentExecutionLogs()
      ]);
      setPermissions(permList);
      setLogs(logList);
    } finally {
      setLoading(false);
    }
  }

  async function handleEmergencyStop(perm: AgentPermission) {
    const newState = !perm.emergency_stopped;
    const confirmMsg = newState 
      ? `Are you sure you want to engage the EMERGENCY STOP for ${perm.name}? All invocations will be halted immediately.`
      : `Resume executions for ${perm.name}?`;

    if (!confirm(confirmMsg)) return;

    setTogglingId(perm.id);
    try {
      await emergencyStopAgent(perm.id, newState, "Manual override from Agents Studio");
      await loadAgentData();
    } catch (err: any) {
      alert(`Emergency stop toggle failed: ${err.message}`);
    } finally {
      setTogglingId(null);
    }
  }

  return (
    <div className="p-8 max-w-7xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-6">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <Bot className="w-6 h-6 text-indigo-400" />
            AI Agent Permission Center & Security Guard
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Server-side capability registry, explicit action allowlists, daily invocation quotas, and instant emergency stop switches.
          </p>
        </div>

        <button
          onClick={loadAgentData}
          className="flex items-center gap-2 bg-slate-800 hover:bg-slate-700 text-slate-200 px-4 py-2 rounded-lg text-sm font-medium transition"
        >
          <RefreshCw className="w-4 h-4" /> Refresh Guard
        </button>
      </div>

      {/* Safety Invariant Notice */}
      <div className="bg-slate-900/60 border border-slate-800 p-4 rounded-xl flex items-start gap-3">
        <Lock className="w-5 h-5 text-indigo-400 shrink-0 mt-0.5" />
        <div className="text-xs text-slate-400 space-y-1">
          <span className="font-semibold text-slate-300">Server-Side Authorization Invariant:</span>
          <p>
            No AI agent has autonomous permission to execute arbitrary system commands, bypass human review gates, or publish publicly. Every invocation is pre-validated through the <code className="text-indigo-300">AgentPermissionGuard</code> against explicit organizational allowlists.
          </p>
        </div>
      </div>

      {/* Agent Capability Cards */}
      {loading ? (
        <div className="py-20 text-center text-slate-500">Loading agent permission registry...</div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {permissions.map((perm) => (
            <div 
              key={perm.id} 
              className={`bg-slate-900 border rounded-xl p-5 space-y-4 transition ${
                perm.emergency_stopped 
                  ? 'border-red-500/50 shadow-lg shadow-red-950/20' 
                  : 'border-slate-800'
              }`}
            >
              {/* Card Header */}
              <div className="flex items-start justify-between">
                <div>
                  <h3 className="font-bold text-white text-base">{perm.name}</h3>
                  <span className="text-xs text-slate-500 font-mono">{perm.agent_type}</span>
                </div>

                <span className={`px-2 py-0.5 rounded text-[11px] font-mono ${
                  perm.emergency_stopped 
                    ? 'bg-red-500/20 text-red-400 font-bold' 
                    : perm.is_enabled 
                    ? 'bg-emerald-500/20 text-emerald-400' 
                    : 'bg-slate-800 text-slate-400'
                }`}>
                  {perm.emergency_stopped ? 'EMERGENCY STOPPED' : perm.is_enabled ? 'AUTHORIZED' : 'DISABLED'}
                </span>
              </div>

              {/* Quota Progress */}
              <div className="space-y-1.5">
                <div className="flex justify-between text-xs font-mono text-slate-400">
                  <span>Daily Quota</span>
                  <span>{perm.daily_invocations_count} / {perm.max_daily_invocations} runs</span>
                </div>
                <div className="h-1.5 w-full bg-slate-800 rounded-full overflow-hidden">
                  <div 
                    style={{ width: `${Math.min((perm.daily_invocations_count / perm.max_daily_invocations) * 100, 100)}%` }} 
                    className="bg-indigo-500 h-full"
                  />
                </div>
              </div>

              {/* Allowed Actions */}
              <div className="space-y-1.5">
                <span className="text-xs font-mono text-slate-500 uppercase tracking-wider">Permitted Actions:</span>
                <div className="flex flex-wrap gap-1">
                  {perm.allowed_actions.map((act, i) => (
                    <span key={i} className="px-2 py-0.5 rounded bg-slate-950 border border-slate-800 text-slate-300 text-[10px] font-mono">
                      {act}
                    </span>
                  ))}
                </div>
              </div>

              {/* Human Approval Required Badge */}
              <div className="flex items-center gap-1.5 text-xs text-amber-400 pt-2 border-t border-slate-800">
                <ShieldCheck className="w-3.5 h-3.5" />
                <span>Mandatory Human Review: Yes</span>
              </div>

              {/* Emergency Stop Button */}
              <button
                onClick={() => handleEmergencyStop(perm)}
                disabled={togglingId === perm.id}
                className={`w-full py-2 rounded-lg text-xs font-bold transition flex items-center justify-center gap-1.5 ${
                  perm.emergency_stopped 
                    ? 'bg-emerald-600 hover:bg-emerald-500 text-white' 
                    : 'bg-red-600/80 hover:bg-red-600 text-white shadow-lg shadow-red-950/40'
                }`}
              >
                <AlertOctagon className="w-4 h-4" />
                {perm.emergency_stopped ? 'Resume Agent Operations' : 'Emergency Stop'}
              </button>
            </div>
          ))}
        </div>
      )}

      {/* Real-time Agent Authorization & Denial Logs */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
        <h2 className="text-base font-bold text-white flex items-center gap-2">
          <Terminal className="w-5 h-5 text-indigo-400" />
          Agent Execution & Security Audit Logs ({logs.length})
        </h2>

        {logs.length === 0 ? (
          <div className="py-8 text-center text-xs text-slate-500">
            No agent execution events logged yet.
          </div>
        ) : (
          <div className="space-y-2">
            {logs.map((log) => (
              <div key={log.id} className="bg-slate-950 border border-slate-800/80 p-3 rounded-lg text-xs flex items-center justify-between">
                <div className="space-y-0.5">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-slate-200">{log.agent_type}</span>
                    <span className="text-slate-500 font-mono">→ {log.action}</span>
                  </div>
                  <p className="text-[11px] text-slate-400">{log.input_summary}</p>
                </div>

                <div className="flex items-center gap-3">
                  <span className="text-[10px] text-slate-500 font-mono">
                    {new Date(log.created_at).toLocaleTimeString()}
                  </span>
                  <span className={`px-2 py-0.5 rounded font-mono text-[10px] ${
                    log.authorized ? 'bg-emerald-500/20 text-emerald-400' : 'bg-red-500/20 text-red-400 font-bold'
                  }`}>
                    {log.authorized ? 'AUTHORIZED' : `DENIED: ${log.denial_reason}`}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

