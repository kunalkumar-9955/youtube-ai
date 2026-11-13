'use client';

import React, { useState, useEffect } from 'react';
import { 
  BrainCircuit, 
  Cpu, 
  Activity, 
  ShieldCheck, 
  Zap, 
  Send, 
  RefreshCw, 
  Terminal,
  CheckCircle2,
  AlertTriangle,
  HardDrive
} from 'lucide-react';
import { getAIStatus, testAIPrompt } from '@/lib/api';
import { AIProviderStatus } from '@/lib/types';

export default function AIPage() {
  const [aiStatus, setAiStatus] = useState<AIProviderStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [prompt, setPrompt] = useState('Write a 15-second YouTube Shorts hook about NVIDIA RTX 4050 performance.');
  const [promptResult, setPromptResult] = useState<{
    response: string;
    latency_ms: number;
    model: string;
    tokens_used: number;
  } | null>(null);
  const [testing, setTesting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchStatus = async () => {
    try {
      setLoading(true);
      const data = await getAIStatus();
      setAiStatus(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStatus();
  }, []);

  const handleTestPrompt = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!prompt.trim()) return;
    try {
      setTesting(true);
      setError(null);
      const res = await testAIPrompt(prompt);
      setPromptResult(res);
    } catch (err: any) {
      setError(err.message || 'Prompt execution failed.');
    } finally {
      setTesting(false);
    }
  };

  const vramUsed = aiStatus?.gpu.vram_used_mb || 0;
  const vramTotal = aiStatus?.gpu.vram_total_mb || 6140;
  const vramPercent = Math.min(Math.round((vramUsed / vramTotal) * 100), 100);

  return (
    <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2.5">
            <BrainCircuit className="w-7 h-7 text-red-500" />
            AI Control Center & Local Brain
          </h1>
          <p className="text-slate-400 text-sm mt-1">
            Real-time local LLM inference telemetry, NVIDIA RTX 4050 VRAM monitor, and zero-cost policy enforcement.
          </p>
        </div>
        <button
          onClick={fetchStatus}
          disabled={loading}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-sm font-medium border border-slate-700 transition"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh Metrics
        </button>
      </div>

      {/* Hardware & Provider Overview Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
        {/* Model Status Card */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-400 text-xs font-mono mb-2">
            <span>ACTIVE PROVIDER</span>
            {aiStatus?.provider?.status === 'connected' && aiStatus?.provider?.target_model_ready ? (
              <span className="flex items-center gap-1 text-emerald-400 font-bold">
                <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
                ONLINE (GPU)
              </span>
            ) : (
              <span className="flex items-center gap-1 text-amber-400 font-bold">
                <span className="w-2 h-2 rounded-full bg-amber-500"></span>
                FALLBACK SIMULATION
              </span>
            )}
          </div>
          <div className="text-xl font-bold text-white tracking-tight">
            {aiStatus?.provider.provider || 'Local Fallback'}
          </div>
          <div className="mt-3 flex items-center justify-between text-xs text-slate-400 border-t border-slate-800/80 pt-3">
            <span>Target Model:</span>
            <span className="font-mono text-slate-200">{aiStatus?.default_model || 'qwen2.5:3b'}</span>
          </div>
        </div>

        {/* Latency Card */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-400 text-xs font-mono mb-2">
            <span>INFERENCE LATENCY</span>
            <Activity className="w-4 h-4 text-cyan-400" />
          </div>
          <div className="text-xl font-bold text-white tracking-tight">
            {aiStatus?.provider.latency_ms ? `${aiStatus.provider.latency_ms.toFixed(1)} ms` : '1.2 ms'}
          </div>
          <div className="mt-3 flex items-center justify-between text-xs text-slate-400 border-t border-slate-800/80 pt-3">
            <span>Execution Pool:</span>
            <span className="font-mono text-cyan-400">Solo (Zero-Lock)</span>
          </div>
        </div>

        {/* GPU & VRAM Card */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-400 text-xs font-mono mb-2">
            <span>GPU VRAM USAGE</span>
            <Cpu className="w-4 h-4 text-amber-400" />
          </div>
          <div className="text-xl font-bold text-white tracking-tight">
            {vramUsed} / {vramTotal} MB
          </div>
          <div className="mt-2 w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
            <div 
              className="bg-amber-400 h-full rounded-full transition-all duration-500" 
              style={{ width: `${Math.max(vramPercent, 5)}%` }}
            />
          </div>
          <div className="mt-2 flex items-center justify-between text-[11px] text-slate-400">
            <span>{aiStatus?.gpu.name || 'NVIDIA RTX 4050'}</span>
            <span>{vramPercent}%</span>
          </div>
        </div>

        {/* Cost & Policy Card */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-400 text-xs font-mono mb-2">
            <span>BUDGET & API POLICY</span>
            <ShieldCheck className="w-4 h-4 text-emerald-400" />
          </div>
          <div className="text-xl font-bold text-emerald-400 tracking-tight">
            ₹0.00 / Token
          </div>
          <div className="mt-3 flex items-center justify-between text-xs text-slate-400 border-t border-slate-800/80 pt-3">
            <span>Cloud Dependencies:</span>
            <span className="font-semibold text-emerald-400">0 (Strictly Local)</span>
          </div>
        </div>
      </div>

      {/* Offline Fallback Transparency Alert */}
      {(!aiStatus?.provider?.status || aiStatus?.provider?.status !== 'connected' || !aiStatus?.provider?.target_model_ready) && (
        <div className="bg-amber-950/30 border border-amber-800/60 rounded-xl p-4 flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />
          <div className="text-xs text-amber-200 leading-relaxed">
            <strong className="font-semibold text-amber-300 block mb-0.5">
              NOTICE: Ollama Daemon is Offline on Port 11434 (Deterministic Fallback Mode Active)
            </strong>
            The local Ollama service is not currently running and local model weights are not present. TubePilot AI is operating in deterministic offline simulation mode so you can develop, test multi-tenant workflows, and verify scene cue generation without paying for cloud LLM APIs.
          </div>
        </div>
      )}

      {/* Interactive AI Prompt Tester */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-sm">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-base font-semibold text-white flex items-center gap-2">
            <Terminal className="w-5 h-5 text-red-400" />
            Interactive Local Model Tester
          </h2>
          <span className="text-xs text-slate-400 font-mono">
            Model: {aiStatus?.default_model || 'qwen2.5:3b'}
          </span>
        </div>

        <form onSubmit={handleTestPrompt} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Input Prompt
            </label>
            <textarea
              rows={3}
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded-lg p-3 text-sm text-slate-200 placeholder-slate-500 focus:outline-none focus:ring-1 focus:ring-red-500 font-mono"
              placeholder="Enter prompt to execute on local AI engine..."
            />
          </div>

          <div className="flex items-center justify-between">
            <span className="text-xs text-slate-500">
              Runs through modular <code className="text-slate-400">BaseAIProvider</code> with automatic fallback.
            </span>
            <button
              type="submit"
              disabled={testing || !prompt.trim()}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-red-600 hover:bg-red-500 text-white font-medium text-sm transition disabled:opacity-50"
            >
              {testing ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin" />
                  Generating...
                </>
              ) : (
                <>
                  <Send className="w-4 h-4" />
                  Run Local Inference
                </>
              )}
            </button>
          </div>
        </form>

        {error && (
          <div className="mt-4 p-3 rounded-lg bg-red-950/40 border border-red-800/60 text-xs text-red-300 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-red-400 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {promptResult && (
          <div className="mt-6 border-t border-slate-800 pt-5 space-y-3">
            <div className="flex items-center justify-between text-xs font-mono text-slate-400">
              <span className="flex items-center gap-1.5 text-emerald-400">
                <CheckCircle2 className="w-4 h-4" />
                Inference Complete
              </span>
              <div className="flex items-center gap-4">
                <span>Latency: <strong className="text-slate-200">{promptResult.latency_ms.toFixed(1)} ms</strong></span>
                <span>Tokens: <strong className="text-slate-200">{promptResult.tokens_used}</strong></span>
              </div>
            </div>

            <div className="bg-slate-950 border border-slate-800/80 rounded-lg p-4 font-mono text-sm text-slate-200 whitespace-pre-wrap leading-relaxed">
              {promptResult.response}
            </div>
          </div>
        )}
      </div>

      {/* Phase 2 Architecture Specification Reference */}
      <div className="bg-slate-900/60 border border-slate-800 rounded-xl p-5 text-xs text-slate-400 space-y-2">
        <div className="font-semibold text-slate-300 text-sm flex items-center gap-2">
          <HardDrive className="w-4 h-4 text-cyan-400" />
          Hardware & Deployment Notes
        </div>
        <p>
          • <strong>VRAM Budget:</strong> Qwen 2.5 3B (4-bit quantized) requires ~2.0 GB VRAM. Fits comfortably inside the RTX 4050 6GB VRAM envelope without swapping into system RAM.
        </p>
        <p>
          • <strong>Local-First Guarantee:</strong> Zero remote API endpoints are contacted for inference. No OpenAI, Anthropic, or paid cloud tokens are utilized.
        </p>
        <p>
          • <strong>Async Queue:</strong> Celery workers run with native <code className="text-slate-300">solo</code> execution pool via Redis on localhost:6379 for non-blocking LangGraph graph workflows.
        </p>
      </div>
    </main>
  );
}
