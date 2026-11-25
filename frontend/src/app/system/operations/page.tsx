'use client';

import React, { useState, useEffect } from 'react';
import {
  Activity,
  Server,
  Cpu,
  HardDrive,
  AlertTriangle,
  CheckCircle2,
  Clock,
  RotateCw,
  RefreshCw,
  XCircle,
  Database,
  ShieldAlert,
  Play,
  Check,
  Zap,
  Terminal,
  Layers,
  Info
} from 'lucide-react';
import {
  getServiceHealthRegistry,
  getHardwareMetrics,
  getTaskExecutions,
  getSystemIncidents,
  cancelTaskExecution,
  triggerTaskRecovery,
  acknowledgeSystemIncident,
  resolveSystemIncident
} from '@/lib/api';
import {
  ServiceRegistryReport,
  ServiceHealthItem,
  HardwareMetrics,
  TaskExecution,
  SystemIncident
} from '@/lib/types';

export default function SystemOperationsPage() {
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [activeTab, setActiveTab] = useState<'services' | 'tasks' | 'incidents' | 'hardware'>('services');

  // Data states
  const [registry, setRegistry] = useState<ServiceRegistryReport | null>(null);
  const [hardware, setHardware] = useState<HardwareMetrics | null>(null);
  const [tasks, setTasks] = useState<TaskExecution[]>([]);
  const [incidents, setIncidents] = useState<SystemIncident[]>([]);

  // Task filter & state
  const [taskStatusFilter, setTaskStatusFilter] = useState<string>('ALL');
  const [incidentSeverityFilter, setIncidentSeverityFilter] = useState<string>('ALL');

  // Action states
  const [recovering, setRecovering] = useState(false);
  const [actionMessage, setActionMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const loadData = async () => {
    try {
      const [regData, hwData, taskData, incData] = await Promise.all([
        getServiceHealthRegistry(),
        getHardwareMetrics(),
        getTaskExecutions(),
        getSystemIncidents()
      ]);
      setRegistry(regData);
      setHardware(hwData);
      setTasks(taskData);
      setIncidents(incData);
    } catch (err: any) {
      console.error('Failed to load operations data:', err);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 15000); // 15s auto-refresh
    return () => clearInterval(interval);
  }, []);

  const handleRefresh = () => {
    setRefreshing(true);
    loadData();
  };

  const handleTriggerRecovery = async () => {
    setRecovering(true);
    setActionMessage(null);
    try {
      const res = await triggerTaskRecovery(30);
      setActionMessage({
        type: 'success',
        text: `Recovery complete: ${res.recovery_summary?.recovered_count || 0} task(s) timed out safely, ${res.recovery_summary?.safety_lockout_count || 0} publishing task(s) protected.`
      });
      loadData();
    } catch (err: any) {
      setActionMessage({ type: 'error', text: err.message || 'Recovery failed' });
    } finally {
      setRecovering(false);
    }
  };

  const handleCancelTask = async (taskId: string) => {
    try {
      await cancelTaskExecution(taskId);
      setActionMessage({ type: 'success', text: `Task ${taskId.slice(0, 8)} cancelled successfully.` });
      loadData();
    } catch (err: any) {
      setActionMessage({ type: 'error', text: err.message || 'Failed to cancel task' });
    }
  };

  const handleAcknowledgeIncident = async (id: string) => {
    try {
      await acknowledgeSystemIncident(id);
      loadData();
    } catch (err: any) {
      console.error(err);
    }
  };

  const handleResolveIncident = async (id: string) => {
    const notes = prompt('Enter resolution notes:');
    if (notes === null) return;
    try {
      await resolveSystemIncident(id, notes || 'Resolved by operator in dashboard.');
      loadData();
    } catch (err: any) {
      console.error(err);
    }
  };

  // Filtered views
  const filteredTasks = tasks.filter(t => {
    if (taskStatusFilter === 'ALL') return true;
    if (taskStatusFilter === 'ACTIVE') return ['RUNNING', 'QUEUED', 'RETRYING'].includes(t.status);
    if (taskStatusFilter === 'FAILED') return ['FAILED', 'TIMEOUT'].includes(t.status);
    return t.status === taskStatusFilter;
  });

  const filteredIncidents = incidents.filter(i => {
    if (incidentSeverityFilter === 'ALL') return true;
    return i.severity === incidentSeverityFilter;
  });

  const openIncidentsCount = incidents.filter(i => i.status !== 'RESOLVED').length;
  const criticalIncidentsCount = incidents.filter(i => i.severity === 'CRITICAL' && i.status !== 'RESOLVED').length;
  const activeTasksCount = tasks.filter(t => ['RUNNING', 'QUEUED', 'RETRYING'].includes(t.status)).length;

  return (
    <div className="space-y-6">
      {/* Top Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-5">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2">
              <Activity className="w-6 h-6 text-red-500" />
              Operational Control Center
            </h1>
            <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold border ${
              registry?.status === 'HEALTHY'
                ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
                : registry?.status === 'DEGRADED'
                ? 'bg-amber-500/10 text-amber-400 border-amber-500/30'
                : 'bg-rose-500/10 text-rose-400 border-rose-500/30'
            }`}>
              SYSTEM {registry?.status || 'POLLING'}
            </span>
          </div>
          <p className="text-slate-400 text-sm mt-1">
            Real-time multi-tenant telemetry, async task queues, hardware monitors, and incident resolution.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={handleTriggerRecovery}
            disabled={recovering}
            className="flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 text-xs font-medium transition disabled:opacity-50"
          >
            <RotateCw className={`w-3.5 h-3.5 ${recovering ? 'animate-spin' : ''}`} />
            {recovering ? 'Scanning...' : 'Recover Stuck Tasks'}
          </button>
          <button
            onClick={handleRefresh}
            disabled={refreshing}
            className="flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-red-600 hover:bg-red-500 text-white text-xs font-medium transition disabled:opacity-50 shadow-lg shadow-red-900/30"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`} />
            {refreshing ? 'Refreshing...' : 'Refresh Telemetry'}
          </button>
        </div>
      </div>

      {/* Action Notification Alert */}
      {actionMessage && (
        <div className={`p-4 rounded-xl border flex items-center justify-between text-sm ${
          actionMessage.type === 'success'
            ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
            : 'bg-rose-500/10 border-rose-500/30 text-rose-300'
        }`}>
          <span>{actionMessage.text}</span>
          <button onClick={() => setActionMessage(null)} className="text-xs hover:underline">Dismiss</button>
        </div>
      )}

      {/* Top 4 KPI Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Metric 1: Services */}
        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4 shadow-sm">
          <div className="flex items-center justify-between text-slate-400 text-xs font-medium">
            <span>Subsystems Active</span>
            <Server className="w-4 h-4 text-emerald-400" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-bold text-white">
              {registry?.services?.filter(s => s.status === 'HEALTHY').length || 0}
            </span>
            <span className="text-xs text-slate-400">/ {registry?.service_count || 11} Registered</span>
          </div>
          <p className="text-[11px] text-slate-500 mt-1">Real non-destructive heartbeat</p>
        </div>

        {/* Metric 2: Open Incidents */}
        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4 shadow-sm">
          <div className="flex items-center justify-between text-slate-400 text-xs font-medium">
            <span>Open Incidents</span>
            <AlertTriangle className={`w-4 h-4 ${criticalIncidentsCount > 0 ? 'text-rose-400' : 'text-amber-400'}`} />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className={`text-2xl font-bold ${criticalIncidentsCount > 0 ? 'text-rose-400' : 'text-white'}`}>
              {openIncidentsCount}
            </span>
            {criticalIncidentsCount > 0 && (
              <span className="text-xs text-rose-400 font-semibold">({criticalIncidentsCount} Critical)</span>
            )}
          </div>
          <p className="text-[11px] text-slate-500 mt-1">Triage & resolution queue</p>
        </div>

        {/* Metric 3: Active Tasks */}
        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4 shadow-sm">
          <div className="flex items-center justify-between text-slate-400 text-xs font-medium">
            <span>Async Tasks Active</span>
            <Clock className="w-4 h-4 text-blue-400" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-bold text-white">{activeTasksCount}</span>
            <span className="text-xs text-slate-400">In Celery / Redis Queue</span>
          </div>
          <p className="text-[11px] text-slate-500 mt-1">Concurrency & recovery guarded</p>
        </div>

        {/* Metric 4: Hardware Profile */}
        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4 shadow-sm">
          <div className="flex items-center justify-between text-slate-400 text-xs font-medium">
            <span>Host Resource RAM</span>
            <Cpu className="w-4 h-4 text-purple-400" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-bold text-white">{hardware?.ram?.available_gb || 0} GB</span>
            <span className="text-xs text-slate-400">Available / {hardware?.ram?.total_gb || 16} GB</span>
          </div>
          <p className="text-[11px] text-slate-500 mt-1">{hardware?.gpu?.available ? hardware.gpu.name : 'NVIDIA GPU Guarded'}</p>
        </div>
      </div>

      {/* Tabs Navigation */}
      <div className="border-b border-slate-800 flex items-center space-x-1">
        {[
          { id: 'services', label: 'Service Health Registry', count: registry?.service_count },
          { id: 'tasks', label: 'Task Execution Monitor', count: tasks.length },
          { id: 'incidents', label: 'Incident Triage', count: openIncidentsCount },
          { id: 'hardware', label: 'Hardware Resource Gauges', count: undefined }
        ].map(tab => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id as any)}
            className={`px-4 py-2.5 text-xs font-medium border-b-2 flex items-center gap-2 transition ${
              activeTab === tab.id
                ? 'border-red-500 text-white font-semibold'
                : 'border-transparent text-slate-400 hover:text-slate-200'
            }`}
          >
            {tab.label}
            {tab.count !== undefined && (
              <span className={`px-1.5 py-0.2 rounded text-[10px] ${
                activeTab === tab.id ? 'bg-red-500/20 text-red-300' : 'bg-slate-800 text-slate-400'
              }`}>
                {tab.count}
              </span>
            )}
          </button>
        ))}
      </div>

      {/* TAB 1: SERVICE HEALTH REGISTRY */}
      {activeTab === 'services' && (
        <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden shadow-sm">
          <div className="px-5 py-4 border-b border-slate-800 flex justify-between items-center">
            <div>
              <h2 className="text-sm font-semibold text-white">Registered Subsystem Heartbeats</h2>
              <p className="text-xs text-slate-400">Non-destructive queries verified across local services, daemons, and storage.</p>
            </div>
            <span className="text-[11px] text-slate-500 font-mono">Poll Interval: 15s</span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-800/50 text-slate-400 font-medium border-b border-slate-800">
                <tr>
                  <th className="py-3 px-4">Service</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">Latency</th>
                  <th className="py-3 px-4">Diagnostics / Details</th>
                  <th className="py-3 px-4">Last Checked</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 text-slate-300 font-mono">
                {registry?.services?.map((svc: ServiceHealthItem) => (
                  <tr key={svc.service} className="hover:bg-slate-800/30 transition">
                    <td className="py-3.5 px-4 font-sans font-medium text-white flex items-center gap-2">
                      {svc.service.includes('Postgre') && <Database className="w-4 h-4 text-blue-400" />}
                      {svc.service.includes('Redis') && <Layers className="w-4 h-4 text-red-400" />}
                      {svc.service.includes('Celery') && <Clock className="w-4 h-4 text-emerald-400" />}
                      {svc.service.includes('Ollama') && <Terminal className="w-4 h-4 text-purple-400" />}
                      {svc.service.includes('FFmpeg') && <Zap className="w-4 h-4 text-amber-400" />}
                      {svc.service.includes('Storage') && <HardDrive className="w-4 h-4 text-cyan-400" />}
                      {svc.service}
                    </td>
                    <td className="py-3.5 px-4">
                      <span className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-[11px] font-sans font-medium border ${
                        svc.status === 'HEALTHY'
                          ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
                          : svc.status === 'DEGRADED'
                          ? 'bg-amber-500/10 text-amber-400 border-amber-500/30'
                          : svc.status === 'NOT_CONFIGURED'
                          ? 'bg-slate-700/20 text-slate-400 border-slate-700/40'
                          : 'bg-rose-500/10 text-rose-400 border-rose-500/30'
                      }`}>
                        {svc.status === 'HEALTHY' && <CheckCircle2 className="w-3 h-3" />}
                        {svc.status === 'DEGRADED' && <AlertTriangle className="w-3 h-3" />}
                        {svc.status === 'UNAVAILABLE' && <XCircle className="w-3 h-3" />}
                        {svc.status}
                      </span>
                    </td>
                    <td className="py-3.5 px-4 text-slate-400">
                      {svc.latency_ms > 0 ? `${svc.latency_ms} ms` : '—'}
                    </td>
                    <td className="py-3.5 px-4 max-w-md font-sans text-xs">
                      {svc.error ? (
                        <span className="text-rose-400 font-mono text-[11px] line-clamp-2">{svc.error}</span>
                      ) : (
                        <span className="text-slate-400 line-clamp-1">
                          {Object.entries(svc.details || {})
                            .map(([k, v]) => `${k}: ${v}`)
                            .slice(0, 3)
                            .join(' | ') || 'Operational'}
                        </span>
                      )}
                    </td>
                    <td className="py-3.5 px-4 text-slate-500 text-[11px]">
                      {new Date(svc.last_checked).toLocaleTimeString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 2: TASK EXECUTION LIFECYCLE MONITOR */}
      {activeTab === 'tasks' && (
        <div className="space-y-4">
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-1 bg-slate-900 border border-slate-800 rounded-lg p-1">
              {['ALL', 'ACTIVE', 'FAILED', 'COMPLETED'].map(status => (
                <button
                  key={status}
                  onClick={() => setTaskStatusFilter(status)}
                  className={`px-3 py-1 rounded text-xs font-medium transition ${
                    taskStatusFilter === status ? 'bg-red-600 text-white' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  {status}
                </button>
              ))}
            </div>
            <span className="text-xs text-slate-400">Showing {filteredTasks.length} task executions</span>
          </div>

          <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden shadow-sm">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-800/50 text-slate-400 font-medium border-b border-slate-800">
                  <tr>
                    <th className="py-3 px-4">Task ID</th>
                    <th className="py-3 px-4">Type</th>
                    <th className="py-3 px-4">Status</th>
                    <th className="py-3 px-4">Progress</th>
                    <th className="py-3 px-4">Duration</th>
                    <th className="py-3 px-4">Retries</th>
                    <th className="py-3 px-4">Error / Notes</th>
                    <th className="py-3 px-4 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 font-mono text-slate-300">
                  {filteredTasks.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="py-8 text-center text-slate-500 font-sans">
                        No tasks found matching filter.
                      </td>
                    </tr>
                  ) : (
                    filteredTasks.map(task => (
                      <tr key={task.task_id} className="hover:bg-slate-800/30 transition">
                        <td className="py-3.5 px-4 font-bold text-white">
                          {task.task_id.slice(0, 10)}...
                        </td>
                        <td className="py-3.5 px-4 font-sans font-medium text-slate-200">
                          {task.task_type}
                        </td>
                        <td className="py-3.5 px-4">
                          <span className={`px-2 py-0.5 rounded text-[10px] font-sans font-semibold border ${
                            task.status === 'COMPLETED'
                              ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
                              : task.status === 'RUNNING'
                              ? 'bg-blue-500/10 text-blue-400 border-blue-500/30 animate-pulse'
                              : task.status === 'RETRYING'
                              ? 'bg-amber-500/10 text-amber-400 border-amber-500/30'
                              : task.status === 'TIMEOUT' || task.status === 'FAILED'
                              ? 'bg-rose-500/10 text-rose-400 border-rose-500/30'
                              : 'bg-slate-700/20 text-slate-400 border-slate-700/40'
                          }`}>
                            {task.status}
                          </span>
                        </td>
                        <td className="py-3.5 px-4">
                          <div className="w-24 bg-slate-800 rounded-full h-1.5 overflow-hidden">
                            <div
                              className="bg-red-500 h-1.5 rounded-full"
                              style={{ width: `${task.progress_percent}%` }}
                            />
                          </div>
                          <span className="text-[10px] text-slate-500">{task.progress_percent}%</span>
                        </td>
                        <td className="py-3.5 px-4 text-slate-400">
                          {task.duration_sec > 0 ? `${task.duration_sec}s` : '—'}
                        </td>
                        <td className="py-3.5 px-4 text-slate-400">
                          {task.retry_count} / {task.max_retries}
                        </td>
                        <td className="py-3.5 px-4 max-w-xs font-sans text-xs">
                          {task.error_summary ? (
                            <span className="text-rose-400 text-[11px] line-clamp-1" title={task.error_summary}>
                              {task.error_summary}
                            </span>
                          ) : (
                            <span className="text-slate-500">None</span>
                          )}
                        </td>
                        <td className="py-3.5 px-4 text-right font-sans">
                          {['RUNNING', 'PENDING', 'QUEUED'].includes(task.status) && (
                            <button
                              onClick={() => handleCancelTask(task.task_id)}
                              className="px-2.5 py-1 rounded bg-slate-800 hover:bg-rose-900/40 text-rose-300 border border-slate-700 text-xs font-medium transition"
                            >
                              Cancel
                            </button>
                          )}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: INCIDENT TRIAGE */}
      {activeTab === 'incidents' && (
        <div className="space-y-4">
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-1 bg-slate-900 border border-slate-800 rounded-lg p-1">
              {['ALL', 'CRITICAL', 'HIGH', 'MEDIUM'].map(sev => (
                <button
                  key={sev}
                  onClick={() => setIncidentSeverityFilter(sev)}
                  className={`px-3 py-1 rounded text-xs font-medium transition ${
                    incidentSeverityFilter === sev ? 'bg-red-600 text-white' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  {sev}
                </button>
              ))}
            </div>
            <span className="text-xs text-slate-400">{filteredIncidents.length} incidents logged</span>
          </div>

          <div className="grid grid-cols-1 gap-3">
            {filteredIncidents.length === 0 ? (
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-8 text-center text-slate-400">
                <CheckCircle2 className="w-8 h-8 text-emerald-400 mx-auto mb-2" />
                <p className="font-semibold text-white">Zero Active Incidents</p>
                <p className="text-xs text-slate-500 mt-1">All systems and worker workflows are operating cleanly.</p>
              </div>
            ) : (
              filteredIncidents.map(inc => (
                <div
                  key={inc.id}
                  className={`p-4 rounded-xl border flex flex-col md:flex-row items-start md:items-center justify-between gap-4 transition ${
                    inc.status === 'RESOLVED'
                      ? 'bg-slate-900/40 border-slate-800/50 opacity-60'
                      : inc.severity === 'CRITICAL'
                      ? 'bg-rose-950/20 border-rose-800/40'
                      : 'bg-slate-900 border-slate-800'
                  }`}
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold border ${
                        inc.severity === 'CRITICAL'
                          ? 'bg-rose-500/20 text-rose-400 border-rose-500/40'
                          : inc.severity === 'HIGH'
                          ? 'bg-amber-500/20 text-amber-400 border-amber-500/40'
                          : 'bg-slate-700/20 text-slate-300 border-slate-600/40'
                      }`}>
                        {inc.severity}
                      </span>
                      <span className="text-xs font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-400">
                        {inc.category}
                      </span>
                      <span className={`text-xs font-semibold ${
                        inc.status === 'OPEN' ? 'text-amber-400' : inc.status === 'ACKNOWLEDGED' ? 'text-blue-400' : 'text-emerald-400'
                      }`}>
                        [{inc.status}]
                      </span>
                    </div>
                    <h3 className="text-sm font-semibold text-white">{inc.title}</h3>
                    <p className="text-xs text-slate-400 max-w-3xl">{inc.description}</p>
                    {inc.resolution_notes && (
                      <p className="text-xs text-emerald-400/90 font-mono mt-1">
                        Resolution Notes: {inc.resolution_notes}
                      </p>
                    )}
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    {inc.status === 'OPEN' && (
                      <button
                        onClick={() => handleAcknowledgeIncident(inc.id)}
                        className="px-3 py-1.5 rounded-lg bg-blue-600/20 hover:bg-blue-600/30 text-blue-300 border border-blue-500/30 text-xs font-medium transition"
                      >
                        Acknowledge
                      </button>
                    )}
                    {inc.status !== 'RESOLVED' && (
                      <button
                        onClick={() => handleResolveIncident(inc.id)}
                        className="px-3 py-1.5 rounded-lg bg-emerald-600/20 hover:bg-emerald-600/30 text-emerald-300 border border-emerald-500/30 text-xs font-medium transition"
                      >
                        Resolve
                      </button>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {/* TAB 4: HARDWARE RESOURCE GAUGES */}
      {activeTab === 'hardware' && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {/* CPU & Memory Card */}
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
            <h3 className="text-sm font-semibold text-white flex items-center gap-2">
              <Cpu className="w-4 h-4 text-purple-400" />
              Processor & Memory Allocation
            </h3>

            {/* CPU Bar */}
            <div className="space-y-1.5">
              <div className="flex justify-between text-xs">
                <span className="text-slate-400">CPU Utilization ({hardware?.cpu?.core_count || 8} Logical Cores)</span>
                <span className="text-white font-mono font-bold">{hardware?.cpu?.utilization_percent || 0}%</span>
              </div>
              <div className="w-full bg-slate-800 rounded-full h-2 overflow-hidden">
                <div
                  className="bg-purple-500 h-2 rounded-full transition-all duration-500"
                  style={{ width: `${hardware?.cpu?.utilization_percent || 0}%` }}
                />
              </div>
            </div>

            {/* RAM Bar */}
            <div className="space-y-1.5">
              <div className="flex justify-between text-xs">
                <span className="text-slate-400">System RAM ({hardware?.ram?.available_gb || 0} GB Free)</span>
                <span className="text-white font-mono font-bold">{hardware?.ram?.used_percent || 0}%</span>
              </div>
              <div className="w-full bg-slate-800 rounded-full h-2 overflow-hidden">
                <div
                  className={`h-2 rounded-full transition-all duration-500 ${
                    (hardware?.ram?.used_percent || 0) > 90 ? 'bg-rose-500' : 'bg-emerald-500'
                  }`}
                  style={{ width: `${hardware?.ram?.used_percent || 0}%` }}
                />
              </div>
              <p className="text-[11px] text-slate-500">
                1.5 GB RAM minimum reserved for FFmpeg video assembly jobs.
              </p>
            </div>
          </div>

          {/* GPU & VRAM Card */}
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
            <h3 className="text-sm font-semibold text-white flex items-center gap-2">
              <Zap className="w-4 h-4 text-amber-400" />
              NVIDIA GPU & VRAM Allocation
            </h3>

            <div className="p-3 rounded-lg bg-slate-800/40 border border-slate-800 space-y-2">
              <div className="flex justify-between items-center text-xs">
                <span className="font-semibold text-white">{hardware?.gpu?.name || 'NVIDIA GPU'}</span>
                <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                  hardware?.gpu?.available ? 'bg-emerald-500/20 text-emerald-400' : 'bg-slate-700 text-slate-400'
                }`}>
                  {hardware?.gpu?.available ? 'GPU ACTIVE' : 'GPU STANDBY'}
                </span>
              </div>

              {hardware?.gpu?.available && (
                <div className="space-y-1.5 pt-2">
                  <div className="flex justify-between text-xs">
                    <span className="text-slate-400">VRAM ({hardware.gpu.vram_used_mb}MB / {hardware.gpu.vram_total_mb}MB)</span>
                    <span className="text-white font-mono font-bold">
                      {Math.round((hardware.gpu.vram_used_mb / hardware.gpu.vram_total_mb) * 100)}%
                    </span>
                  </div>
                  <div className="w-full bg-slate-800 rounded-full h-2 overflow-hidden">
                    <div
                      className="bg-amber-500 h-2 rounded-full transition-all duration-500"
                      style={{ width: `${(hardware.gpu.vram_used_mb / hardware.gpu.vram_total_mb) * 100}%` }}
                    />
                  </div>
                  <div className="flex justify-between text-[11px] text-slate-400 pt-1">
                    <span>Temp: {hardware.gpu.temperature_c}°C</span>
                    <span>GPU Compute Util: {hardware.gpu.gpu_util_percent}%</span>
                  </div>
                </div>
              )}
            </div>

            {/* Disk Gauge */}
            <div className="space-y-1.5">
              <div className="flex justify-between text-xs">
                <span className="text-slate-400">Disk ({hardware?.disk?.drive}) - {hardware?.disk?.free_gb} GB Free</span>
                <span className="text-white font-mono font-bold">{hardware?.disk?.used_percent}%</span>
              </div>
              <div className="w-full bg-slate-800 rounded-full h-2 overflow-hidden">
                <div
                  className="bg-cyan-500 h-2 rounded-full transition-all duration-500"
                  style={{ width: `${hardware?.disk?.used_percent || 0}%` }}
                />
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

