import React, { useEffect, useState } from 'react';
import { CheckCircle2, Lock, ShieldAlert } from 'lucide-react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api } from '../api/client';
import type { VerificationSession } from '../types';

export const VerificationPage: React.FC = () => {
  const { investigationId, candidateId } = useParams<{ investigationId: string; candidateId: string }>();
  const navigate = useNavigate();
  const [session, setSession] = useState<VerificationSession | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [result, setResult] = useState<{ status: string; message: string; attempts_remaining: number } | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!investigationId || !candidateId) return;
    setLoading(true);
    api
      .post<VerificationSession>('/api/verification/start', {
        investigation_id: investigationId,
        found_report_id: candidateId,
      })
      .then((s) => setSession(s))
      .catch((err) => setError(err instanceof Error ? err.message : 'Unable to start verification'))
      .finally(() => setLoading(false));
  }, [investigationId, candidateId]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!session) return;
    setError('');
    setSubmitting(true);
    try {
      const payload = {
        answers: session.questions.map((q) => ({
          question_id: q.question_id,
          answer: answers[q.question_id] || '',
        })),
      };
      const res = await api.post<{
        status: string;
        message: string;
        attempts_remaining: number;
      }>(`/api/verification/${session.session_id}/submit`, payload);
      setResult(res);
      if (res.status === 'verified' || res.status === 'escalated') {
        await api.post('/api/recovery/request', {
          investigation_id: investigationId,
          found_report_id: candidateId,
          handover_location: 'Central Campus Security Desk',
        });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Verification submission failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="mx-auto max-w-2xl px-4 py-10 sm:px-6">
      <div className="glass-card p-6 sm:p-8 space-y-6">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-violet-600/20 text-violet-400">
            <Lock className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white">Secret Ownership Verification</h1>
            <p className="text-xs text-slate-400">
              Answer the private identifying questions recorded by the finder. Max 3 attempts.
            </p>
          </div>
        </div>

        {loading ? (
          <p className="text-sm text-slate-400">Generating secure verification session...</p>
        ) : error ? (
          <div role="alert" className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-200">
            {error}
          </div>
        ) : session ? (
          <>
            <div className="flex items-center justify-between text-xs text-slate-400 border-b border-slate-800 pb-3">
              <span>Session: {session.session_id}</span>
              <span>
                Expires: {new Date(session.expires_at).toLocaleTimeString()}
              </span>
            </div>

            {result ? (
              <div className="space-y-4">
                <div
                  role="status"
                  className={`rounded-xl border p-4 text-sm ${
                    result.status === 'verified'
                      ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-200'
                      : result.status === 'escalated'
                      ? 'border-amber-500/40 bg-amber-500/10 text-amber-200'
                      : 'border-rose-500/40 bg-rose-500/10 text-rose-200'
                  }`}
                >
                  <div className="flex items-center gap-2 font-semibold mb-1">
                    {result.status === 'verified' ? (
                      <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                    ) : (
                      <ShieldAlert className="h-4 w-4" aria-hidden="true" />
                    )}
                    Status: {result.status.toUpperCase()}
                  </div>
                  <p>{result.message}</p>
                </div>

                {(result.status === 'verified' || result.status === 'escalated') ? (
                  <button type="button" onClick={() => navigate('/recovery')} className="btn-primary w-full">
                    Open Recovery Center
                  </button>
                ) : result.attempts_remaining > 0 ? (
                  <button type="button" onClick={() => setResult(null)} className="btn-secondary w-full">
                    Try Again ({result.attempts_remaining} attempts remaining)
                  </button>
                ) : (
                  <Link to="/dashboard" className="btn-secondary w-full">
                    Return to Dashboard
                  </Link>
                )}
              </div>
            ) : (
              <form onSubmit={handleSubmit} className="space-y-4">
                {session.questions.map((q, idx) => (
                  <div key={q.question_id}>
                    <label htmlFor={q.question_id} className="block text-sm font-medium text-slate-200 mb-1.5">
                      {idx + 1}. {q.question_text}
                    </label>
                    <input
                      id={q.question_id}
                      type="text"
                      required
                      value={answers[q.question_id] || ''}
                      onChange={(e) => setAnswers({ ...answers, [q.question_id]: e.target.value })}
                      className="input-field"
                      placeholder="Enter your answer..."
                    />
                  </div>
                ))}
                <button type="submit" disabled={submitting} className="btn-primary w-full">
                  {submitting ? 'Verifying Answers...' : 'Submit Ownership Answers'}
                </button>
              </form>
            )}
          </>
        ) : null}
      </div>
    </main>
  );
};
