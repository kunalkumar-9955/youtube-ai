'use client';

import React, { useState, useEffect } from 'react';
import { 
  Workflow, Play, Pause, Power, Clock, CheckCircle, 
  XCircle, AlertTriangle, ShieldCheck, RefreshCw, ListOrdered
} from 'lucide-react';
import { 
  getAutomationWorkflows, runAutomationWorkflow, toggleWorkflowState, 
  getAutomationExecutions, getChannels 
} from '@/lib/api';
import { AutomationWorkflow, AutomationExecution, YouTubeChannel } from '@/lib/types';

export default function AutomationsPage() {
  const [channels, setChannels] = useState<YouTubeChannel[]>([]);
  const [selectedChannel, setSelectedChannel] = useState<string>('');
  const [workflows, setWorkflows] = useState<AutomationWorkflow[]>([]);
  const [executions, setExecutions] = useState<AutomationExecution[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [runningId, setRunningId] = useState<string | null>(null);
  const [selectedExecution, setSelectedExecution] = useState<AutomationExecution | null>(null);

  useEffect(() => {
    loadInitialData();
  }, []);

  async function loadInitialData() {
    setLoading(true);
    try {
      const chList = await getChannels();
      setChannels(chList);
      const chId = chList.length > 0 ? chList[0].id : '';
      setSelectedChannel(chId);

      const [wfList, exList] = await Promise.all([
        getAutomationWorkflows(chId),
        getAutomationExecutions()
      ]);
      setWorkflows(wfList);
      setExecutions(exList);
      if (exList.length > 0) setSelectedExecution(exList[0]);
    } finally {
      setLoading(false);
    }
  }

  async function handleToggle(workflowId: string, action: 'enable' | 'disable' | 'pause' | 'resume') {
    try {
      await toggleWorkflowState(workflowId, action);
      const wfList = await getAutomationWorkflows(selectedChannel);
      setWorkflows(wfList);
    } catch (err: any) {
      alert(`Toggle failed: ${err.message}`);
    }
  }

  async function handleRunNow(workflowId: string) {
    setRunningId(workflowId);
    try {
      const res = await runAutomationWorkflow(workflowId);
      alert(`Workflow execution completed with status: ${res.status}`);
      const [wfList, exList] = await Promise.all([
        getAutomationWorkflows(selectedChannel),
        getAutomationExecutions()
      ]);
      setWorkflows(wfList);
      setExecutions(exList);
      if (exList.length > 0) setSelectedExecution(exList[0]);
    } catch (err: any) {
      alert(`Execution failed: ${err.message}`);
    } finally {
      setRunningId(null);
    }
  }

  return (
    <div className="p-8 max-w-7xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-6">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <Workflow className="w-6 h-6 text-emerald-500" />
            Autonomous Automation Engine & Control Center
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Configure, pause, and monitor asynchronous background operations. Enforces task idempotency and human sign-off gates.
          </p>
        </div>

        <button
          onClick={loadInitialData}
          className="flex items-center gap-2 bg-slate-800 hover:bg-slate-700 text-slate-200 px-4 py-2 rounded-lg text-sm font-medium transition"
        >
          <RefreshCw className="w-4 h-4" /> Refresh Status
        </button>
      </div>

      {/* Safety Policy Notice */}
      <div className="bg-slate-900/60 border border-slate-800 p-4 rounded-xl flex items-start gap-3">
        <ShieldCheck className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
        <div className="text-xs text-slate-400 space-y-1">
          <span className="font-semibold text-slate-300">Safety Invariant & Idempotency:</span>
          <p>
            Automated workflows analyze, prepare, and structure content internally. They possess zero autonomous authorization to execute public replies or public publishing. Concurrency execution locks prevent race conditions and duplicate task executions.
          </p>
        </div>
      </div>

      {/* Workflows List */}
      <div className="space-y-4">
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <ListOrdered className="w-5 h-5 text-slate-400" />
          Configured Workflow Pipelines ({workflows.length})
        </h2>

        {loading ? (
          <div className="py-12 text-center text-slate-500">Loading workflows...</div>
        ) : workflows.length === 0 ? (
          <div className="py-12 text-center border border-dashed border-slate-800 rounded-xl text-slate-400">
            No workflows found. Initialized by system on first channel connection.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {workflows.map((wf) => (
              <div key={wf.id} className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
                <div className="flex items-start justify-between">
                  <div>
                    <h3 className="font-bold text-white text-base">{wf.name}</h3>
                    <span className="text-xs text-indigo-400 font-mono">{wf.workflow_type}</span>
                  </div>

                  <div className="flex items-center gap-2">
                    <span className={`px-2 py-0.5 rounded text-xs font-mono ${
                      wf.is_paused 
                        ? 'bg-amber-500/20 text-amber-400' 
                        : wf.is_enabled 
                        ? 'bg-emerald-500/20 text-emerald-400' 
                        : 'bg-slate-800 text-slate-400'
                    }`}>
                      {wf.is_paused ? 'PAUSED' : wf.is_enabled ? 'ENABLED' : 'DISABLED'}
                    </span>
                  </div>
                </div>

                <p className="text-xs text-slate-400">{wf.description || "Automated scheduled pipeline."}</p>

                <div className="text-[11px] text-slate-500 flex items-center justify-between font-mono pt-2 border-t border-slate-800">
                  <span>Interval: {wf.schedule_interval_hours}h</span>
                  <span>Last Run: {wf.last_run_at ? new Date(wf.last_run_at).toLocaleTimeString() : 'Never'}</span>
                </div>

                {/* Control Actions */}
                <div className="flex items-center justify-between pt-2">
                  <div className="flex items-center gap-2">
                    {wf.is_paused ? (
                      <button
                        onClick={() => handleToggle(wf.id, 'resume')}
                        className="flex items-center gap-1 text-xs bg-emerald-600/20 text-emerald-400 hover:bg-emerald-600/30 px-3 py-1 rounded"
                      >
                        <Play className="w-3 h-3" /> Resume
                      </button>
                    ) : (
                      <button
                        onClick={() => handleToggle(wf.id, 'pause')}
                        className="flex items-center gap-1 text-xs bg-amber-600/20 text-amber-400 hover:bg-amber-600/30 px-3 py-1 rounded"
                      >
                        <Pause className="w-3 h-3" /> Pause
                      </button>
                    )}

                    <button
                      onClick={() => handleToggle(wf.id, wf.is_enabled ? 'disable' : 'enable')}
                      className={`flex items-center gap-1 text-xs px-3 py-1 rounded ${
                        wf.is_enabled ? 'bg-slate-800 text-slate-400 hover:text-white' : 'bg-slate-700 text-white'
                      }`}
                    >
                      <Power className="w-3 h-3" /> {wf.is_enabled ? 'Disable' : 'Enable'}
                    </button>
                  </div>

                  <button
                    onClick={() => handleRunNow(wf.id)}
                    disabled={runningId === wf.id}
                    className="flex items-center gap-1 bg-emerald-600 hover:bg-emerald-500 text-white px-3 py-1 rounded text-xs font-medium transition"
                  >
                    <Play className={`w-3 h-3 ${runningId === wf.id ? 'animate-spin' : ''}`} />
                    {runningId === wf.id ? 'Running...' : 'Run Now'}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Execution History & Audit Traces */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 pt-6">
        {/* Executions Table */}
        <div className="lg:col-span-2 bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
          <h2 className="text-base font-bold text-white flex items-center gap-2">
            <Clock className="w-5 h-5 text-indigo-400" />
            Recent Execution Audit Logs ({executions.length})
          </h2>

          <div className="space-y-2">
            {executions.map((ex) => (
              <div 
                key={ex.id}
                onClick={() => setSelectedExecution(ex)}
                className={`p-3 rounded-lg border text-xs cursor-pointer transition flex items-center justify-between ${
                  selectedExecution?.id === ex.id 
                    ? 'bg-slate-800 border-indigo-500' 
                    : 'bg-slate-950 border-slate-800/80 hover:border-slate-700'
                }`}
              >
                <div>
                  <div className="font-semibold text-white">{ex.workflow_name}</div>
                  <span className="text-[11px] text-slate-500 font-mono">
                    {new Date(ex.started_at).toLocaleString()}
                  </span>
                </div>

                <div className="flex items-center gap-3">
                  <span className="text-slate-400 font-mono text-[11px]">
                    {ex.items_processed} items
                  </span>
                  <span className={`px-2 py-0.5 rounded font-mono text-[10px] ${
                    ex.status === 'SUCCESS' ? 'bg-emerald-500/20 text-emerald-400' : 'bg-red-500/20 text-red-400'
                  }`}>
                    {ex.status}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Step Inspector Detail Drawer */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
          <h2 className="text-base font-bold text-white">Execution Step Traces</h2>
          {selectedExecution ? (
            <div className="space-y-3">
              <div className="text-xs space-y-1 font-mono text-slate-400 border-b border-slate-800 pb-3">
                <div>ID: {selectedExecution.execution_id}</div>
                <div>Status: <span className="text-white font-bold">{selectedExecution.status}</span></div>
                {selectedExecution.requires_human_attention && (
                  <div className="text-amber-400 mt-1 flex items-center gap-1 font-sans text-xs">
                    <AlertTriangle className="w-3.5 h-3.5" />
                    {selectedExecution.human_attention_reason}
                  </div>
                )}
              </div>

              <div className="space-y-2">
                {selectedExecution.step_logs.map((step, idx) => (
                  <div key={idx} className="bg-slate-950 p-2.5 rounded border border-slate-800 text-xs space-y-1">
                    <div className="flex items-center justify-between font-mono">
                      <span className="font-bold text-indigo-400">{step.step}</span>
                      <span className="text-[10px] text-slate-500">{step.status}</span>
                    </div>
                    <pre className="text-[10px] text-slate-300 font-mono overflow-x-auto p-1 bg-slate-900 rounded">
                      {JSON.stringify(step.details, null, 2)}
                    </pre>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="text-xs text-slate-500">Select an execution to inspect step traces.</div>
          )}
        </div>
      </div>
    </div>
  );
}

