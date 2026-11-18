'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { 
  Bell, CheckCircle, Clock, AlertTriangle, ShieldAlert, 
  ArrowRight, CheckCheck, RefreshCw
} from 'lucide-react';
import { 
  getNotifications, markNotificationRead, markAllNotificationsRead 
} from '@/lib/api';
import { UserNotification } from '@/lib/types';

export default function NotificationsPage() {
  const [notifications, setNotifications] = useState<UserNotification[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [activeCategory, setActiveCategory] = useState<string>('ALL');

  useEffect(() => {
    loadNotifications();
  }, [activeCategory]);

  async function loadNotifications() {
    setLoading(true);
    try {
      const params: any = {};
      if (activeCategory !== 'ALL') {
        params.category = activeCategory;
      }
      const data = await getNotifications(params);
      setNotifications(data);
    } finally {
      setLoading(false);
    }
  }

  async function handleMarkRead(id: string) {
    try {
      await markNotificationRead(id);
      loadNotifications();
    } catch (err: any) {
      alert(err.message);
    }
  }

  async function handleMarkAllRead() {
    try {
      await markAllNotificationsRead();
      loadNotifications();
    } catch (err: any) {
      alert(err.message);
    }
  }

  const priorityBadges: Record<string, string> = {
    URGENT: 'bg-red-500/20 text-red-400 border-red-500/30',
    HIGH: 'bg-amber-500/20 text-amber-400 border-amber-500/30',
    NORMAL: 'bg-indigo-500/20 text-indigo-400 border-indigo-500/30',
    LOW: 'bg-slate-500/20 text-slate-400 border-slate-500/30',
  };

  return (
    <div className="p-8 max-w-5xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-6">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <Bell className="w-6 h-6 text-indigo-400" />
            In-App Notification Center
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Real-time operational alerts, human approval requests, and automated intelligence reports.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={handleMarkAllRead}
            className="flex items-center gap-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 px-3.5 py-2 rounded-lg text-xs font-medium transition"
          >
            <CheckCheck className="w-4 h-4 text-emerald-400" /> Mark All Read
          </button>
          <button
            onClick={loadNotifications}
            className="p-2 bg-slate-800 hover:bg-slate-700 text-slate-400 hover:text-white rounded-lg transition"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Filter Category Chips */}
      <div className="flex flex-wrap gap-2">
        {['ALL', 'APPROVAL_REQUIRED', 'REPLY_SUGGESTION_READY', 'PUBLISHING_READINESS', 'ANALYTICS_REPORT', 'AUTOMATION_FAILED'].map((cat) => (
          <button
            key={cat}
            onClick={() => setActiveCategory(cat)}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
              activeCategory === cat 
                ? 'bg-slate-800 text-white border-slate-600' 
                : 'bg-slate-900 text-slate-400 border-slate-800 hover:text-slate-200'
            }`}
          >
            {cat.replace(/_/g, ' ')}
          </button>
        ))}
      </div>

      {/* Notification List */}
      {loading ? (
        <div className="py-20 text-center text-slate-500">Loading notifications...</div>
      ) : notifications.length === 0 ? (
        <div className="py-20 text-center border border-dashed border-slate-800 rounded-xl text-slate-500">
          <Bell className="w-8 h-8 mx-auto mb-2 opacity-40" />
          <p>No notifications matching this category.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {notifications.map((n) => (
            <div 
              key={n.id}
              className={`p-4 rounded-xl border transition flex items-start justify-between gap-4 ${
                n.is_read 
                  ? 'bg-slate-950/60 border-slate-800/60 text-slate-400' 
                  : 'bg-slate-900 border-slate-700 shadow-sm'
              }`}
            >
              <div className="space-y-1.5">
                <div className="flex items-center gap-2">
                  <span className={`px-2 py-0.5 rounded text-[10px] font-mono border ${priorityBadges[n.priority] || priorityBadges.NORMAL}`}>
                    {n.priority}
                  </span>
                  <span className="text-xs text-slate-500 font-mono">
                    {n.category.replace(/_/g, ' ')}
                  </span>
                  <span className="text-xs text-slate-600">•</span>
                  <span className="text-xs text-slate-500 font-mono">
                    {new Date(n.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                  </span>
                </div>

                <h3 className={`text-sm font-semibold ${n.is_read ? 'text-slate-300' : 'text-white'}`}>
                  {n.title}
                </h3>
                <p className="text-xs text-slate-400">{n.message}</p>
              </div>

              {/* Action Link & Mark Read */}
              <div className="flex items-center gap-2 shrink-0">
                {n.action_url && (
                  <Link
                    href={n.action_url}
                    className="flex items-center gap-1 text-xs bg-indigo-600/20 text-indigo-400 hover:bg-indigo-600/30 px-3 py-1.5 rounded-lg font-medium transition"
                  >
                    View <ArrowRight className="w-3 h-3" />
                  </Link>
                )}

                {!n.is_read && (
                  <button
                    onClick={() => handleMarkRead(n.id)}
                    className="p-1.5 text-slate-500 hover:text-slate-300 transition"
                    title="Mark as read"
                  >
                    <CheckCircle className="w-4 h-4" />
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

