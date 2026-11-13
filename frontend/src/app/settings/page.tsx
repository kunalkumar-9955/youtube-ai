import React from 'react';
import Header from '@/components/layout/Header';
import { getSystemHealth } from '@/lib/api';
import { Settings, Cpu, HardDrive, Shield } from 'lucide-react';

export default async function SettingsPage() {
  const health = await getSystemHealth();

  return (
    <div className="flex-1 flex flex-col bg-slate-950 min-h-screen">
      <Header isBackendHealthy={health.status === 'healthy'} />

      <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-6">
        <div>
          <h1 className="text-xl font-bold text-white flex items-center gap-2">
            <Settings className="w-6 h-6 text-slate-400" />
            System & Hardware Settings
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Local hardware configuration, AI model parameters, and safety policies.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {/* Hardware Profile */}
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
            <div className="flex items-center space-x-2 text-sm font-semibold text-white">
              <HardDrive className="w-4 h-4 text-blue-400" />
              <span>Target Hardware Environment</span>
            </div>
            <div className="space-y-2 text-xs">
              <div className="flex justify-between py-1.5 border-b border-slate-800">
                <span className="text-slate-400">GPU</span>
                <span className="text-white font-mono">NVIDIA GeForce RTX 4050 (6 GB VRAM)</span>
              </div>
              <div className="flex justify-between py-1.5 border-b border-slate-800">
                <span className="text-slate-400">System RAM</span>
                <span className="text-white font-mono">16 GB DDR5</span>
              </div>
              <div className="flex justify-between py-1.5 border-b border-slate-800">
                <span className="text-slate-400">Storage</span>
                <span className="text-white font-mono">256 GB NVMe SSD</span>
              </div>
              <div className="flex justify-between py-1.5 border-b border-slate-800">
                <span className="text-slate-400">OS</span>
                <span className="text-white font-mono">Windows 11</span>
              </div>
            </div>
          </div>

          {/* AI Orchestration Config */}
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
            <div className="flex items-center space-x-2 text-sm font-semibold text-white">
              <Cpu className="w-4 h-4 text-purple-400" />
              <span>Free-First AI Model Selection</span>
            </div>
            <div className="space-y-2 text-xs">
              <div className="flex justify-between py-1.5 border-b border-slate-800">
                <span className="text-slate-400">Local LLM Engine</span>
                <span className="text-emerald-400 font-mono">Ollama (Local-First)</span>
              </div>
              <div className="flex justify-between py-1.5 border-b border-slate-800">
                <span className="text-slate-400">Default Model</span>
                <span className="text-white font-mono">llama3.2:3b / qwen2.5:7b (Q4)</span>
              </div>
              <div className="flex justify-between py-1.5 border-b border-slate-800">
                <span className="text-slate-400">TTS Engine</span>
                <span className="text-white font-mono">Piper TTS (Local ₹0)</span>
              </div>
              <div className="flex justify-between py-1.5 border-b border-slate-800">
                <span className="text-slate-400">Video Synthesis</span>
                <span className="text-white font-mono">FFmpeg Hardware Accelerated</span>
              </div>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}

