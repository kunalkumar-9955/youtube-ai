'use client';

import React, { useState, useEffect } from 'react';
import Header from '@/components/layout/Header';
import { getVideoDrafts, approveDraft, rejectDraft, triggerKillSwitch } from '@/lib/api';
import { 
  ShieldCheck, 
  CheckCircle2, 
  AlertCircle, 
  XCircle, 
  OctagonAlert, 
  FileCheck, 
  FileText, 
  Lock,
  Eye,
  AlertTriangle
} from 'lucide-react';

export default function ApprovalsPage() {
  const [drafts, setDrafts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedDraft, setSelectedDraft] = useState<any>(null);

  // Modal State
  const [approvalModalOpen, setApprovalModalOpen] = useState(false);
  const [rejectModalOpen, setRejectModalOpen] = useState(false);
  const [isPublicAuth, setIsPublicAuth] = useState(false);
  const [notes, setNotes] = useState('');
  const [rejectReason, setRejectReason] = useState('');
  const [actionLoading, setActionLoading] = useState(false);

  useEffect(() => {
    loadDrafts();
  }, []);

  const loadDrafts = async () => {
    setLoading(true);
    try {
      const data = await getVideoDrafts();
      setDrafts(data);
      if (data.length > 0 && !selectedDraft) {
        setSelectedDraft(data[0]);
      }
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  const handleApprove = async () => {
    if (!selectedDraft) return;
    setActionLoading(true);
    try {
      await approveDraft({
        draft_id: selectedDraft.id,
        is_public_authorized: isPublicAuth,
        notes: notes,
      });
      setApprovalModalOpen(false);
      loadDrafts();
      alert('Human approval successfully recorded with cryptographic hash binding!');
    } catch (err: any) {
      alert('Approval failed: ' + (err.message || 'Unknown error'));
    } finally {
      setActionLoading(false);
    }
  };

  const handleReject = async () => {
    if (!selectedDraft) return;
    setActionLoading(true);
    try {
      await rejectDraft(selectedDraft.id, rejectReason);
      setRejectModalOpen(false);
      loadDrafts();
      alert('Draft rejected and returned to drafting state.');
    } catch (err: any) {
      alert('Rejection failed: ' + (err.message || 'Unknown error'));
    } finally {
      setActionLoading(false);
    }
  };

  const handleKillSwitch = async () => {
    if (!selectedDraft) return;
    const confirmStop = confirm(
      'EMERGENCY PUBLISHING KILL SWITCH:\n\nThis will immediately halt any active uploads, cancel all scheduled releases, and invalidate prior sign-offs for this draft.\n\nProceed?'
    );
    if (!confirmStop) return;

    try {
      await triggerKillSwitch(selectedDraft.id, 'Emergency user intervention via Approvals Studio');
      loadDrafts();
      alert('Emergency kill switch tripped successfully. Publishing operations permanently cancelled.');
    } catch (err: any) {
      alert('Failed to activate kill switch: ' + err.message);
    }
  };

  return (
    <div className="flex-1 flex flex-col bg-slate-950 min-h-screen text-slate-100">
      <Header isBackendHealthy={true} />

      <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-6">
        {/* Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800 pb-6">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2.5">
              <ShieldCheck className="w-6 h-6 text-emerald-400" />
              Human-in-the-Loop Approval Gateway
            </h1>
            <p className="text-xs text-slate-400 mt-1">
              Mandatory security gatekeeper: AI can prepare content, but can NEVER publish without affirmative human authorization.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-[11px] font-mono px-2.5 py-1 rounded-md bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
              Policy: Locked Strict
            </span>
          </div>
        </div>

        {/* Content Columns */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
          {/* Draft List Queue (4 Cols) */}
          <div className="lg:col-span-4 space-y-3">
            <h2 className="text-xs font-semibold text-slate-400 uppercase tracking-wider">
              Draft Queue ({drafts.length})
            </h2>

            <div className="space-y-2">
              {drafts.map((d) => {
                const isSelected = selectedDraft?.id === d.id;
                return (
                  <div
                    key={d.id}
                    onClick={() => setSelectedDraft(d)}
                    className={`p-3.5 rounded-xl border cursor-pointer transition-all ${
                      isSelected
                        ? 'bg-slate-900 border-red-500/50 shadow-md shadow-red-950/20'
                        : 'bg-slate-900/60 border-slate-800 hover:border-slate-700'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <span className="text-sm font-semibold text-white line-clamp-1">{d.title}</span>
                      <span className={`text-[10px] font-mono px-2 py-0.5 rounded shrink-0 ${
                        d.status === 'APPROVED' ? 'bg-emerald-500/10 text-emerald-400' :
                        d.status === 'PENDING_APPROVAL' ? 'bg-amber-500/10 text-amber-400' : 'bg-slate-800 text-slate-400'
                      }`}>
                        {d.status}
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-400 mt-1">{d.channel_title}</p>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Inspection & Action Pane (8 Cols) */}
          <div className="lg:col-span-8 space-y-6">
            {selectedDraft ? (
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-6">
                {/* Draft Header */}
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800 pb-5">
                  <div>
                    <span className="text-[11px] font-mono text-slate-400 block mb-1">DRAFT INSPECTION</span>
                    <h3 className="text-lg font-bold text-white">{selectedDraft.title}</h3>
                    <p className="text-xs text-slate-400 mt-0.5">Channel: {selectedDraft.channel_title}</p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {/* Approve Button */}
                    <button
                      onClick={() => setApprovalModalOpen(true)}
                      disabled={['QUALITY_FAILED', 'NEEDS_REVISION', 'REJECTED', 'GENERATING'].includes(selectedDraft.status)}
                      title={['QUALITY_FAILED', 'NEEDS_REVISION', 'REJECTED'].includes(selectedDraft.status) ? 'Blocked: Draft did not pass quality gate' : 'Grant human approval'}
                      className="bg-emerald-600 hover:bg-emerald-500 disabled:bg-slate-800 disabled:text-slate-500 disabled:cursor-not-allowed text-white font-medium px-4 py-2 rounded-lg text-xs transition-colors flex items-center gap-1.5 shadow-md shadow-emerald-950/40"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" /> Approve Draft
                    </button>

                    {/* Reject Button */}
                    <button
                      onClick={() => setRejectModalOpen(true)}
                      className="bg-slate-800 hover:bg-slate-700 text-slate-200 font-medium px-3.5 py-2 rounded-lg text-xs transition-colors flex items-center gap-1.5"
                    >
                      <XCircle className="w-3.5 h-3.5" /> Reject
                    </button>

                    {/* Emergency Kill Switch */}
                    <button
                      onClick={handleKillSwitch}
                      className="bg-red-950/60 hover:bg-red-900/80 border border-red-500/40 text-red-300 font-medium px-3.5 py-2 rounded-lg text-xs transition-colors flex items-center gap-1.5"
                      title="Instantly halts all uploads and cancels release"
                    >
                      <OctagonAlert className="w-3.5 h-3.5 text-red-400" /> Kill Switch
                    </button>
                  </div>
                </div>

                {/* Cryptographic Hash & Verification Badge */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                  <div className="bg-slate-950 p-3 rounded-lg border border-slate-800 space-y-1">
                    <span className="text-slate-400 block font-semibold text-[11px]">Rendered Video Cut:</span>
                    <p className="text-[11px] font-mono text-slate-300 truncate">
                      {selectedDraft.video_file_path || 'No video file compiled'}
                    </p>
                  </div>

                  <div className="bg-slate-950 p-3 rounded-lg border border-slate-800 space-y-1">
                    <span className="text-slate-400 block font-semibold text-[11px]">SHA-256 Binary Hash:</span>
                    <p className="text-[11px] font-mono text-emerald-400 truncate">
                      {selectedDraft.video_file_hash || 'Pending compilation'}
                    </p>
                  </div>
                </div>

                {/* Script & Narration Slate */}
                <div className="space-y-2">
                  <span className="text-xs font-semibold text-slate-300 flex items-center gap-1.5">
                    <FileText className="w-3.5 h-3.5 text-blue-400" /> Script / Narration Content
                  </span>
                  <div className="bg-slate-950 border border-slate-800 rounded-lg p-4 text-xs text-slate-300 font-mono max-h-48 overflow-y-auto leading-relaxed">
                    {selectedDraft.script || 'No script text entered.'}
                  </div>
                </div>

                {/* YouTube Description */}
                <div className="space-y-2">
                  <span className="text-xs font-semibold text-slate-300 flex items-center gap-1.5">
                    <FileCheck className="w-3.5 h-3.5 text-emerald-400" /> Prepared YouTube Description
                  </span>
                  <div className="bg-slate-950 border border-slate-800 rounded-lg p-4 text-xs text-slate-300 font-mono max-h-36 overflow-y-auto leading-relaxed whitespace-pre-wrap">
                    {selectedDraft.description || 'No description entered.'}
                  </div>
                </div>
              </div>
            ) : (
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-12 text-center text-slate-400">
                <CheckCircle2 className="w-10 h-10 text-emerald-500/40 mx-auto mb-2" />
                <p className="text-sm font-medium text-slate-300">Approval Queue is Clear</p>
                <p className="text-xs text-slate-500 mt-1">Select a draft on the left to inspect its script and binary hash.</p>
              </div>
            )}
          </div>
        </div>

        {/* Approval Modal */}
        {approvalModalOpen && (
          <div className="fixed inset-0 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4 z-50">
            <div className="bg-slate-900 border border-slate-800 rounded-xl max-w-md w-full p-6 space-y-5">
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <ShieldCheck className="w-5 h-5 text-emerald-400" />
                Authorize Human Approval
              </h3>

              <p className="text-xs text-slate-300 leading-relaxed">
                You are granting affirmative sign-off for <strong>&quot;{selectedDraft?.title}&quot;</strong>.
                This will bind the current video file binary and script metadata cryptographically.
              </p>

              <div className="bg-slate-950 p-3.5 rounded-lg border border-slate-800 space-y-2">
                <label className="flex items-start gap-2.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={isPublicAuth}
                    onChange={(e) => setIsPublicAuth(e.target.checked)}
                    className="mt-0.5 rounded border-slate-700 bg-slate-900 text-red-600 focus:ring-0"
                  />
                  <span className="text-xs text-slate-300">
                    <strong>Authorize Public Broadcasting:</strong> Permit this video to be pushed publicly to YouTube. (If unchecked, video will remain locked to Private staging).
                  </span>
                </label>
              </div>

              <div>
                <label className="text-xs font-medium text-slate-300 block mb-1">Sign-Off Notes</label>
                <input
                  type="text"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Optional review notes or changelog"
                  className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-emerald-500"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  onClick={() => setApprovalModalOpen(false)}
                  className="px-4 py-2 rounded-lg text-xs font-medium text-slate-400 hover:bg-slate-800"
                >
                  Cancel
                </button>
                <button
                  onClick={handleApprove}
                  disabled={actionLoading}
                  className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white rounded-lg text-xs font-medium shadow-md shadow-emerald-950/40"
                >
                  {actionLoading ? 'Recording Sign-Off...' : 'Confirm Sign-Off'}
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Reject Modal */}
        {rejectModalOpen && (
          <div className="fixed inset-0 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4 z-50">
            <div className="bg-slate-900 border border-slate-800 rounded-xl max-w-md w-full p-6 space-y-4">
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <XCircle className="w-5 h-5 text-red-400" />
                Reject Video Draft
              </h3>

              <p className="text-xs text-slate-400">
                Please provide rejection feedback so the script or media pipeline can be re-tuned.
              </p>

              <div>
                <textarea
                  rows={3}
                  value={rejectReason}
                  onChange={(e) => setRejectReason(e.target.value)}
                  placeholder="Reason for revision request..."
                  className="w-full bg-slate-950 border border-slate-800 rounded-lg p-3 text-xs text-slate-200 focus:outline-none focus:border-red-500"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  onClick={() => setRejectModalOpen(false)}
                  className="px-4 py-2 rounded-lg text-xs font-medium text-slate-400 hover:bg-slate-800"
                >
                  Cancel
                </button>
                <button
                  onClick={handleReject}
                  disabled={actionLoading}
                  className="px-4 py-2 bg-red-600 hover:bg-red-500 text-white rounded-lg text-xs font-medium"
                >
                  Confirm Rejection
                </button>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
