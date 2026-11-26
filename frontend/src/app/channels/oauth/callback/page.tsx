'use client';

import React, { useEffect, useState, Suspense } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { completeOAuthCallback } from '@/lib/api';
import { CheckCircle, AlertTriangle, RefreshCw, Youtube } from 'lucide-react';

function OAuthCallbackContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [status, setStatus] = useState<'exchanging' | 'success' | 'error'>('exchanging');
  const [message, setMessage] = useState<string>('Exchanging authorization code with YouTube API...');

  useEffect(() => {
    const code = searchParams.get('code');
    const state = searchParams.get('state');
    const error = searchParams.get('error');

    if (error) {
      setStatus('error');
      setMessage(`Authorization failed: ${error}`);
      return;
    }

    if (!code || !state) {
      setStatus('error');
      setMessage('Missing OAuth authorization code or state parameter.');
      return;
    }

    async function handleExchange() {
      try {
        const currentOrigin = window.location.origin;
        const redirectUri = `${currentOrigin}/channels/oauth/callback`;
        await completeOAuthCallback(code!, state!, redirectUri);
        setStatus('success');
        setMessage('Channel successfully authenticated! Redirecting to Channels Manager...');
        setTimeout(() => {
          router.push('/channels');
        }, 2000);
      } catch (err: any) {
        setStatus('error');
        setMessage(err.message || 'Failed to exchange authorization tokens with Google API.');
      }
    }

    handleExchange();
  }, [searchParams, router]);

  return (
    <div className="min-h-screen bg-slate-950 flex items-center justify-center p-6 text-slate-100">
      <div className="max-w-md w-full bg-slate-900 border border-slate-800 rounded-2xl p-8 text-center space-y-6 shadow-2xl">
        <div className="w-14 h-14 rounded-2xl bg-red-600/20 border border-red-500/30 flex items-center justify-center mx-auto text-red-500">
          <Youtube className="w-8 h-8" />
        </div>

        <div>
          <h2 className="text-xl font-bold text-white">Google OAuth Authentication</h2>
          <p className="text-xs text-slate-400 mt-1">Connecting YouTube Channel to TubePilot AI Workspace</p>
        </div>

        <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 text-sm flex items-center justify-center gap-3">
          {status === 'exchanging' && (
            <>
              <RefreshCw className="w-5 h-5 text-indigo-400 animate-spin shrink-0" />
              <span className="text-slate-300">{message}</span>
            </>
          )}
          {status === 'success' && (
            <>
              <CheckCircle className="w-5 h-5 text-emerald-400 shrink-0" />
              <span className="text-emerald-300">{message}</span>
            </>
          )}
          {status === 'error' && (
            <>
              <AlertTriangle className="w-5 h-5 text-rose-400 shrink-0" />
              <span className="text-rose-300">{message}</span>
            </>
          )}
        </div>

        {status === 'error' && (
          <button
            onClick={() => router.push('/channels')}
            className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-xs font-semibold rounded-lg text-slate-200 transition"
          >
            Return to Channels
          </button>
        )}
      </div>
    </div>
  );
}

export default function OAuthCallbackPage() {
  return (
    <Suspense fallback={
      <div className="min-h-screen bg-slate-950 flex items-center justify-center text-slate-400 text-sm">
        Processing authorization callback...
      </div>
    }>
      <OAuthCallbackContent />
    </Suspense>
  );
}
