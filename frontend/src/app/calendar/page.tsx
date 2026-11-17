'use client';

import React, { useState, useEffect } from 'react';
import Header from '@/components/layout/Header';
import { getCalendarMonthView, scheduleDraft, getVideoDrafts } from '@/lib/api';
import { 
  Calendar as CalendarIcon, 
  Clock, 
  Plus, 
  ChevronLeft, 
  ChevronRight, 
  CheckCircle2, 
  AlertCircle, 
  ShieldCheck, 
  Lock,
  Globe
} from 'lucide-react';

export default function ContentCalendarPage() {
  const [currentDate, setCurrentDate] = useState(new Date());
  const [calendarItems, setCalendarItems] = useState<any[]>([]);
  const [drafts, setDrafts] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  // Modal State
  const [showModal, setShowModal] = useState(false);
  const [selectedDraftId, setSelectedDraftId] = useState('');
  const [scheduleDate, setScheduleDate] = useState('');
  const [scheduleTime, setScheduleTime] = useState('18:00');
  const [visibility, setVisibility] = useState<'PRIVATE' | 'UNLISTED' | 'PUBLIC'>('PRIVATE');
  const [userTz, setUserTz] = useState('UTC');

  useEffect(() => {
    // Detect browser timezone
    try {
      setUserTz(Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC');
    } catch {
      setUserTz('UTC');
    }
    loadMonth(currentDate.getFullYear(), currentDate.getMonth() + 1);
    getVideoDrafts().then(setDrafts).catch(() => {});
  }, []);

  const loadMonth = async (year: number, month: number) => {
    setLoading(true);
    try {
      const items = await getCalendarMonthView(year, month, userTz);
      setCalendarItems(items);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  const handlePrevMonth = () => {
    const prev = new Date(currentDate.getFullYear(), currentDate.getMonth() - 1, 1);
    setCurrentDate(prev);
    loadMonth(prev.getFullYear(), prev.getMonth() + 1);
  };

  const handleNextMonth = () => {
    const next = new Date(currentDate.getFullYear(), currentDate.getMonth() + 1, 1);
    setCurrentDate(next);
    loadMonth(next.getFullYear(), next.getMonth() + 1);
  };

  const handleScheduleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedDraftId || !scheduleDate || !scheduleTime) return;

    try {
      const dtString = `${scheduleDate}T${scheduleTime}:00Z`;
      await scheduleDraft({
        draft_id: selectedDraftId,
        scheduled_time_utc: dtString,
        user_timezone: userTz,
        visibility: visibility
      });
      setShowModal(false);
      loadMonth(currentDate.getFullYear(), currentDate.getMonth() + 1);
      alert('Video draft scheduled successfully!');
    } catch (err: any) {
      alert(err.message || 'Failed to schedule draft');
    }
  };

  const monthName = currentDate.toLocaleString('default', { month: 'long', year: 'numeric' });

  return (
    <div className="flex-1 flex flex-col bg-slate-950 min-h-screen text-slate-100">
      <Header isBackendHealthy={true} />

      <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-6">
        {/* Page Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800 pb-6">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2.5">
              <CalendarIcon className="w-6 h-6 text-red-500" />
              Content Calendar & Scheduler
            </h1>
            <p className="text-xs text-slate-400 mt-1">
              Visual monthly schedule matrix with UTC storage and local timezone rendering.
            </p>
          </div>

          <div className="flex items-center gap-3">
            <span className="text-xs font-mono text-slate-400 flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-800">
              <Globe className="w-3.5 h-3.5 text-blue-400" /> TZ: {userTz}
            </span>

            <button
              onClick={() => setShowModal(true)}
              className="bg-red-600 hover:bg-red-500 text-white font-medium px-4 py-2 rounded-lg text-xs transition-colors flex items-center gap-2 shadow-lg shadow-red-950/40"
            >
              <Plus className="w-4 h-4" /> Schedule Video
            </button>
          </div>
        </div>

        {/* Safety Gate Banner */}
        <div className="bg-slate-900/60 border border-slate-800 rounded-xl p-4 flex items-center gap-3 text-xs text-slate-300">
          <ShieldCheck className="w-5 h-5 text-emerald-400 shrink-0" />
          <span>
            <strong>Mandatory Safety Rule:</strong> Scheduling a video does not bypass human sign-off. The publishing gateway validates human approval immediately prior to upload execution.
          </span>
        </div>

        {/* Calendar Month Navigation */}
        <div className="flex items-center justify-between bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="flex items-center gap-3">
            <button
              onClick={handlePrevMonth}
              className="p-1.5 rounded-lg hover:bg-slate-800 text-slate-400 hover:text-white"
            >
              <ChevronLeft className="w-5 h-5" />
            </button>
            <h2 className="text-base font-bold text-white min-w-[160px] text-center">
              {monthName}
            </h2>
            <button
              onClick={handleNextMonth}
              className="p-1.5 rounded-lg hover:bg-slate-800 text-slate-400 hover:text-white"
            >
              <ChevronRight className="w-5 h-5" />
            </button>
          </div>

          <span className="text-xs text-slate-400">
            {calendarItems.length} video{calendarItems.length === 1 ? '' : 's'} scheduled this month
          </span>
        </div>

        {/* Calendar Items Table / List */}
        {calendarItems.length > 0 ? (
          <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden">
            <table className="w-full text-left text-xs text-slate-300">
              <thead className="bg-slate-950/80 border-b border-slate-800 text-slate-400 uppercase font-mono text-[10px]">
                <tr>
                  <th className="py-3 px-4">Date & Time</th>
                  <th className="py-3 px-4">Video Title</th>
                  <th className="py-3 px-4">Channel</th>
                  <th className="py-3 px-4">Visibility</th>
                  <th className="py-3 px-4">Approval State</th>
                  <th className="py-3 px-4">Upload Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {calendarItems.map((item) => (
                  <tr key={item.schedule_id} className="hover:bg-slate-800/30">
                    <td className="py-3 px-4 font-mono text-slate-200">
                      {item.date} <span className="text-slate-500">at</span> {item.time}
                    </td>
                    <td className="py-3 px-4 font-medium text-white max-w-xs truncate">
                      {item.title}
                    </td>
                    <td className="py-3 px-4 text-slate-400">
                      {item.channel_title}
                    </td>
                    <td className="py-3 px-4">
                      <span className={`px-2 py-0.5 rounded text-[10px] font-mono ${
                        item.visibility === 'PUBLIC'
                          ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                          : 'bg-slate-800 text-slate-300'
                      }`}>
                        {item.visibility}
                      </span>
                    </td>
                    <td className="py-3 px-4">
                      {item.is_approved ? (
                        <span className="text-emerald-400 flex items-center gap-1 font-medium">
                          <CheckCircle2 className="w-3.5 h-3.5" /> Approved
                        </span>
                      ) : (
                        <span className="text-amber-400 flex items-center gap-1 font-medium">
                          <AlertCircle className="w-3.5 h-3.5" /> Review Pending
                        </span>
                      )}
                    </td>
                    <td className="py-3 px-4 font-mono text-slate-400">
                      {item.status}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-12 text-center text-slate-400 space-y-3">
            <CalendarIcon className="w-10 h-10 text-slate-600 mx-auto" />
            <p className="text-sm font-medium text-slate-300">No Content Scheduled for {monthName}</p>
            <p className="text-xs text-slate-500 max-w-md mx-auto">
              Approved video packages can be queued for release at specific time slots. Use the &quot;Schedule Video&quot; button above.
            </p>
          </div>
        )}

        {/* Schedule Modal */}
        {showModal && (
          <div className="fixed inset-0 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4 z-50">
            <div className="bg-slate-900 border border-slate-800 rounded-xl max-w-md w-full p-6 space-y-5">
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <Clock className="w-5 h-5 text-red-500" />
                Schedule Video Publication
              </h3>

              <form onSubmit={handleScheduleSubmit} className="space-y-4">
                <div>
                  <label className="text-xs font-medium text-slate-300 block mb-1.5">Select Approved Draft</label>
                  <select
                    value={selectedDraftId}
                    onChange={(e) => setSelectedDraftId(e.target.value)}
                    required
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-red-500"
                  >
                    <option value="">-- Choose a video draft --</option>
                    {drafts.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.title} ({d.status})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="text-xs font-medium text-slate-300 block mb-1.5">Date</label>
                    <input
                      type="date"
                      value={scheduleDate}
                      onChange={(e) => setScheduleDate(e.target.value)}
                      required
                      className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-red-500"
                    />
                  </div>
                  <div>
                    <label className="text-xs font-medium text-slate-300 block mb-1.5">Time ({userTz})</label>
                    <input
                      type="time"
                      value={scheduleTime}
                      onChange={(e) => setScheduleTime(e.target.value)}
                      required
                      className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-red-500"
                    />
                  </div>
                </div>

                <div>
                  <label className="text-xs font-medium text-slate-300 block mb-1.5">Target Visibility</label>
                  <select
                    value={visibility}
                    onChange={(e: any) => setVisibility(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-red-500"
                  >
                    <option value="PRIVATE">Private (Recommended Default)</option>
                    <option value="UNLISTED">Unlisted</option>
                    <option value="PUBLIC">Public (Requires Human Sign-off)</option>
                  </select>
                </div>

                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => setShowModal(false)}
                    className="px-4 py-2 rounded-lg text-xs font-medium text-slate-400 hover:bg-slate-800"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="px-4 py-2 bg-red-600 hover:bg-red-500 text-white rounded-lg text-xs font-medium shadow-md"
                  >
                    Confirm Schedule
                  </button>
                </div>
              </form>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}

