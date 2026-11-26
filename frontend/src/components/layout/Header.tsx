'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { ShieldAlert, Server, Bell, RefreshCw, User, LogOut, LogIn } from 'lucide-react';
import { logoutUser } from '@/lib/api';

interface HeaderProps {
  isBackendHealthy: boolean;
  onRefresh?: () => void;
}

export default function Header({ isBackendHealthy, onRefresh }: HeaderProps) {
  const [hasToken, setHasToken] = useState(false);

  useEffect(() => {
    if (typeof window !== 'undefined') {
      setHasToken(!!localStorage.getItem('tubepilot_access_token'));
    }
  }, []);

  const handleLogout = async () => {
    await logoutUser();
    setHasToken(false);
    window.location.reload();
  };

  return (
    <header className="h-16 bg-slate-900/80 backdrop-blur-md border-b border-slate-800 px-6 flex items-center justify-between sticky top-0 z-40">
      <div className="flex items-center space-x-3">
        <h1 className="text-base font-semibold text-white">Executive Control Center</h1>
        <span className="text-slate-600">/</span>
        <span className="text-xs px-2 py-0.5 rounded-full bg-indigo-500/20 text-indigo-300 border border-indigo-500/30 font-mono font-medium">
          Version 1.0 Release
        </span>
      </div>

      <div className="flex items-center space-x-4">
        {/* Backend Connectivity Status Indicator */}
        <div className="flex items-center space-x-2 text-xs bg-slate-800/80 px-3 py-1.5 rounded-lg border border-slate-700/60">
          <Server className="w-3.5 h-3.5 text-slate-400" />
          <span className="text-slate-400">Backend API:</span>
          {isBackendHealthy ? (
            <span className="flex items-center text-emerald-400 font-medium">
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse mr-1.5"></span>
              Connected
            </span>
          ) : (
            <span className="flex items-center text-amber-400 font-medium">
              <span className="w-2 h-2 rounded-full bg-amber-400 mr-1.5"></span>
              Offline / Standby
            </span>
          )}
        </div>

        {/* Human Gatekeeper Alert Pill */}
        <div className="hidden md:flex items-center space-x-1.5 text-xs bg-red-950/40 text-red-300 border border-red-800/40 px-3 py-1.5 rounded-lg">
          <ShieldAlert className="w-3.5 h-3.5 text-red-400" />
          <span>Human Sign-Off: <strong className="text-red-200">Active</strong></span>
        </div>

        {/* Operator Session State */}
        {hasToken ? (
          <button
            onClick={handleLogout}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-white text-xs font-medium border border-slate-700 transition"
            title="Sign out of workspace"
          >
            <LogOut className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Logout</span>
          </button>
        ) : (
          <div className="flex items-center gap-2">
            <Link
              href="/login"
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold shadow transition"
            >
              <LogIn className="w-3.5 h-3.5" />
              <span>Sign In</span>
            </Link>
          </div>
        )}

        {onRefresh && (
          <button
            onClick={onRefresh}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
            title="Refresh Status"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        )}
      </div>
    </header>
  );
}

