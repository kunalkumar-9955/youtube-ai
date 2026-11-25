'use client';

import React from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { 
  LayoutDashboard, 
  Youtube, 
  ShieldCheck, 
  Settings, 
  Cpu, 
  Layers,
  BrainCircuit,
  Compass,
  Sparkles,
  ScrollText,
  History,
  Clapperboard,
  Target,
  BarChart3,
  Calendar,
  UploadCloud,
  MessageSquare,
  Users,
  Workflow,
  Bot,
  Bell,
  Activity,
  TrendingUp
} from 'lucide-react';

const navItems = [
  { name: 'Dashboard', href: '/', icon: LayoutDashboard },
  { name: 'AI Control Center', href: '/ai', icon: BrainCircuit, badge: 'Local' },
  { name: 'Channel Intelligence', href: '/intelligence', icon: TrendingUp, badge: 'Phase 7' },
  { name: 'Research Studio', href: '/research', icon: Compass },
  { name: 'Topic Discovery', href: '/topics', icon: Sparkles },
  { name: 'Script Studio', href: '/scripts', icon: ScrollText },
  { name: 'Video Production', href: '/production', icon: Clapperboard, badge: 'FFmpeg' },
  { name: 'SEO Studio', href: '/seo', icon: Target, badge: 'AI' },
  { name: 'Channel Analytics', href: '/analytics', icon: BarChart3 },
  { name: 'Content Calendar', href: '/calendar', icon: Calendar },
  { name: 'Upload Gateway', href: '/publishing', icon: UploadCloud, badge: 'Safe' },
  { name: 'Community Manager', href: '/community', icon: MessageSquare, badge: 'AI' },
  { name: 'Audience Intel', href: '/audience', icon: Users },
  { name: 'Automations', href: '/automations', icon: Workflow, badge: 'Auto' },
  { name: 'AI Agents', href: '/agents', icon: Bot, badge: 'Guard' },
  { name: 'Operations & Reliability', href: '/system/operations', icon: Activity, badge: 'SaaS' },
  { name: 'Notifications', href: '/notifications', icon: Bell },
  { name: 'Human Approvals', href: '/approvals', icon: ShieldCheck, badge: 'Required' },
  { name: 'YouTube Channels', href: '/channels', icon: Youtube },
  { name: 'Agent History', href: '/history', icon: History },
  { name: 'System Settings', href: '/settings', icon: Settings },
];

export default function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="w-64 bg-slate-900 border-r border-slate-800 flex flex-col h-screen sticky top-0">
      {/* Brand Header */}
      <div className="h-16 flex items-center px-6 border-b border-slate-800 space-x-3">
        <div className="w-9 h-9 rounded-lg bg-red-600 flex items-center justify-center shadow-lg shadow-red-900/40">
          <Youtube className="w-5 h-5 text-white" />
        </div>
        <div>
          <span className="font-bold text-lg tracking-tight text-white flex items-center gap-1.5">
            TubePilot <span className="text-xs px-1.5 py-0.5 rounded bg-red-500/20 text-red-400 font-mono font-medium">AI</span>
          </span>
          <p className="text-[10px] text-slate-400 font-mono uppercase tracking-wider">Free-First SaaS</p>
        </div>
      </div>

      {/* Navigation Links */}
      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = pathname === item.href;
          return (
            <Link
              key={item.name}
              href={item.href}
              className={`flex items-center justify-between px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                isActive
                  ? 'bg-red-600/15 text-red-400 border border-red-500/30'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/60'
              }`}
            >
              <div className="flex items-center space-x-3">
                <Icon className={`w-4 h-4 ${isActive ? 'text-red-400' : 'text-slate-400'}`} />
                <span>{item.name}</span>
              </div>
              {item.badge && (
                <span className="text-[10px] uppercase font-semibold px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
                  {item.badge}
                </span>
              )}
            </Link>
          );
        })}
      </nav>

      {/* Safety & Environment Policy Footer */}
      <div className="p-4 border-t border-slate-800 bg-slate-950/60">
        <div className="flex items-center space-x-2 text-xs text-slate-300">
          <ShieldCheck className="w-4 h-4 text-emerald-400 shrink-0" />
          <span className="font-medium">Zero-API Cost Policy</span>
        </div>
        <p className="mt-1 text-[11px] text-slate-400 leading-relaxed">
          Local AI models & strictly enforced human approval before publish.
        </p>
      </div>
    </aside>
  );
}

