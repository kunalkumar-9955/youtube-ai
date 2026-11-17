'use client';

import React, { useState, useEffect } from 'react';
import Header from '@/components/layout/Header';
import { 
  getPublishingStatus, 
  getVideoDrafts, 
  preFlightUploadCheck, 
  executeUpload, 
  getUploadHistory 
} from '@/lib/api';
import { 
  UploadCloud, 
  CheckCircle2, 
  AlertTriangle, 
  ShieldCheck, 
  Lock, 
  Eye, 
  FileCheck, 
  History,
  ExternalLink
} from 'lucide-react';

export default function PublishingGatewayPage() {
  const [publishingStatus, setPublishingStatus] = useState<any>(null);
  const [drafts, setDrafts] = useState<any[]>([]);
  const [selectedDraftId, setSelectedDraftId] = useState('');
  const [visibility, setVisibility] = useState<'PRIVATE' | 'UNLISTED' | 'PUBLIC'>('PRIVATE');
  const [preCheck, setPreCheck] = useState<any>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState<any>(null);
  const [historyItems, setHistoryItems] = useState<any[]>([]);

  useEffect(() => {
    getPublishingStatus().then(setPublishingStatus).catch(() => {});
    getVideoDrafts().then((data) => {
      setDrafts(data);
      if (data.length > 0) setSelectedDraftId(data[0].id);
    }).catch(() => {});
    loadHistory();
  }, []);

  const loadHistory = async () => {
    try {
      const data = await getUploadHistory();
      setHistoryItems(data);
    } catch (e) {
      console.error(e);
    }
  };

  const handlePreFlight = async () => {
    if (!selectedDraftId) return;
    try {
      const res = await preFlightUploadCheck(selectedDraftId, visibility);
      setPreCheck(res);
    } catch (err: any) {
      setPreCheck({ valid: false, error: err.message || 'Pre-flight check failed' });
    }
  };

  const handleExecuteUpload = async () => {
    if (!selectedDraftId) return;
    if (visibility === 'PUBLIC') {
      const confirmPublic = confirm(
        'CRITICAL SAFETY CONFIRMATION:\nYou have selected PUBLIC visibility. This will broadcast this video to the public YouTube audience.\n\nAre you sure you want to proceed?'
      );
      if (!confirmPublic) return;
    }

    setUploading(true);
    try {
      const res = await executeUpload({
        draft_id: selectedDraftId,
        visibility: visibility,
      });
      setUploadResult(res);
      loadHistory();
      alert('Upload executed successfully!');
    } catch (err: any) {
      alert('Upload failed: ' + (err.message || 'Unknown error'));
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="flex-1 flex flex-col bg-slate-950 min-h-screen text-slate-100">
      <Header isBackendHealthy={true} />

      <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-8">
        {/* Title */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800 pb-6">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2.5">
              <UploadCloud className="w-6 h-6 text-red-500" />
              Secure YouTube Upload Gateway
            </h1>
            <p className="text-xs text-slate-400 mt-1">
              Resumable YouTube Data API v3 upload engine with cryptographic pre-flight verification.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-[11px] font-mono px-2.5 py-1 rounded-md bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 flex items-center gap-1.5">
              <ShieldCheck className="w-3.5 h-3.5" /> Human Approval Mandatory
            </span>
            <span className="text-[11px] font-mono px-2.5 py-1 rounded-md bg-slate-800 text-slate-300">
              Default: PRIVATE
            </span>
          </div>
        </div>

        {/* Upload Execution Workspace */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
          {/* Controls Column (5 Cols) */}
          <div className="lg:col-span-5 space-y-6">
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-5">
              <h2 className="text-sm font-semibold text-white flex items-center gap-2">
                <FileCheck className="w-4 h-4 text-blue-400" />
                Upload Preparation & Targets
              </h2>

              <div className="space-y-4">
                <div>
                  <label className="text-xs font-medium text-slate-300 block mb-1.5">Select Video Draft</label>
                  <select
                    value={selectedDraftId}
                    onChange={(e) => {
                      setSelectedDraftId(e.target.value);
                      setPreCheck(null);
                    }}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-red-500"
                  >
                    {drafts.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.title} [{d.status}]
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="text-xs font-medium text-slate-300 block mb-1.5">Target Visibility</label>
                  <select
                    value={visibility}
                    onChange={(e: any) => {
                      setVisibility(e.target.value);
                      setPreCheck(null);
                    }}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-red-500"
                  >
                    <option value="PRIVATE">Private (Safest / Staging)</option>
                    <option value="UNLISTED">Unlisted (Shareable Link)</option>
                    <option value="PUBLIC">Public (Live Broadcast - Requires Sign-Off)</option>
                  </select>
                </div>

                <div className="flex gap-2 pt-2">
                  <button
                    onClick={handlePreFlight}
                    className="flex-1 bg-slate-800 hover:bg-slate-700 text-white font-medium py-2 rounded-lg text-xs transition-colors"
                  >
                    Run Pre-Flight Check
                  </button>

                  <button
                    onClick={handleExecuteUpload}
                    disabled={uploading || (preCheck && !preCheck.valid)}
                    className="flex-1 bg-red-600 hover:bg-red-500 disabled:opacity-50 text-white font-medium py-2 rounded-lg text-xs transition-colors flex items-center justify-center gap-1.5 shadow-md"
                  >
                    <UploadCloud className="w-4 h-4" />
                    {uploading ? 'Streaming Chunks...' : 'Execute Upload'}
                  </button>
                </div>
              </div>
            </div>

            {/* Pre-Flight Inspection Details */}
            {preCheck && (
              <div className={`border rounded-xl p-5 space-y-3 ${
                preCheck.valid ? 'bg-emerald-950/20 border-emerald-500/30' : 'bg-red-950/20 border-red-500/30'
              }`}>
                <div className="flex items-center gap-2">
                  {preCheck.valid ? (
                    <CheckCircle2 className="w-5 h-5 text-emerald-400" />
                  ) : (
                    <AlertTriangle className="w-5 h-5 text-red-400" />
                  )}
                  <h3 className={`text-sm font-semibold ${preCheck.valid ? 'text-emerald-300' : 'text-red-300'}`}>
                    {preCheck.valid ? 'Pre-Flight Checklist Passed' : 'Pre-Flight Safety Rejection'}
                  </h3>
                </div>

                {preCheck.valid ? (
                  <div className="space-y-1.5 text-xs text-slate-300">
                    <p>• Channel: <strong>{preCheck.channel_title}</strong></p>
                    <p>• File Size: <strong>{(preCheck.file_size_bytes / 1024 / 1024).toFixed(2)} MB</strong></p>
                    <p className="font-mono text-[11px] truncate">• SHA-256: {preCheck.video_hash}</p>
                    <p>• Active OAuth: <strong>{preCheck.has_active_oauth ? 'Connected' : 'Offline Simulation'}</strong></p>
                  </div>
                ) : (
                  <p className="text-xs text-red-200">
                    {preCheck.error}
                  </p>
                )}
              </div>
            )}
          </div>

          {/* Upload Status / Telemetry (7 Cols) */}
          <div className="lg:col-span-7 space-y-6">
            {uploadResult ? (
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                    <CheckCircle2 className="w-5 h-5 text-emerald-400" />
                    Upload Completed Successfully
                  </h3>
                  <span className="text-xs font-mono px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                    {uploadResult.status}
                  </span>
                </div>

                <div className="space-y-2 text-xs text-slate-300 bg-slate-950 p-4 rounded-lg border border-slate-800">
                  <p>YouTube Video ID: <strong className="font-mono text-white">{uploadResult.youtube_video_id}</strong></p>
                  <p>Uploaded Bytes: <strong>{uploadResult.bytes_uploaded?.toLocaleString()}</strong></p>
                  <p>Visibility: <strong className="uppercase">{uploadResult.visibility}</strong></p>
                  {uploadResult.error_message && (
                    <p className="text-amber-400 text-[11px]">{uploadResult.error_message}</p>
                  )}
                </div>
              </div>
            ) : (
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-12 text-center text-slate-400 space-y-3">
                <UploadCloud className="w-10 h-10 text-slate-600 mx-auto" />
                <p className="text-sm font-medium text-slate-300">Ready for Resumable Upload</p>
                <p className="text-xs text-slate-500 max-w-sm mx-auto">
                  Select an approved video draft on the left, verify its pre-flight file integrity, and trigger the upload pipeline.
                </p>
              </div>
            )}

            {/* Historical Upload Sessions */}
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-4">
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <History className="w-4 h-4 text-purple-400" />
                Upload History & Audit Sessions
              </h3>

              {historyItems.length > 0 ? (
                <div className="space-y-2.5">
                  {historyItems.slice(0, 5).map((item) => (
                    <div
                      key={item.id}
                      className="bg-slate-950 border border-slate-800/80 rounded-lg p-3 flex items-center justify-between text-xs"
                    >
                      <div>
                        <span className="font-medium text-white block">{item.draft_title}</span>
                        <span className="text-[11px] text-slate-500 font-mono">
                          ID: {item.youtube_video_id || 'N/A'} • {new Date(item.created_at).toLocaleString()}
                        </span>
                      </div>
                      <div className="text-right">
                        <span className={`px-2 py-0.5 rounded text-[10px] font-mono ${
                          item.status === 'COMPLETED' ? 'bg-emerald-500/10 text-emerald-400' : 'bg-slate-800 text-slate-400'
                        }`}>
                          {item.status}
                        </span>
                        <span className="block text-[11px] text-slate-400 uppercase mt-0.5">{item.visibility}</span>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-500 text-center py-4">No prior uploads recorded in this workspace.</p>
              )}
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}

