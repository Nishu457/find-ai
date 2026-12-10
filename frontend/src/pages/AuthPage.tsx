import React, { useCallback, useState } from 'react';
import { KeyRound, UserPlus } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { AlertBanner } from '../components/AlertBanner';
import { GoogleSignInButton } from '../components/GoogleSignInButton';
import { useAuth } from '../context/AuthContext';
import { getErrorMessage } from '../api/client';

export const AuthPage: React.FC = () => {
  const { login, register, loginWithGoogle } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [campusId, setCampusId] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleGoogleCredential = useCallback(
    async (credential: string) => {
      setError('');
      setSubmitting(true);
      try {
        const user = await loginWithGoogle(credential);
        navigate(user.role === 'admin' ? '/admin' : '/dashboard');
      } finally {
        setSubmitting(false);
      }
    },
    [loginWithGoogle, navigate]
  );

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const user =
        mode === 'login'
          ? await login(email, password)
          : await register(name, email, password, campusId);
      navigate(user.role === 'admin' ? '/admin' : '/dashboard');
    } catch (err) {
      setError(getErrorMessage(err, 'Authentication failed'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="mx-auto max-w-md px-4 py-14">
      <div className="glass-card p-6 sm:p-8 space-y-6">
        <div className="text-center space-y-1">
          <h1 className="text-xl font-bold text-white">
            {mode === 'login' ? 'Sign In to FINDR AI' : 'Create Student Account'}
          </h1>
          <p className="text-xs text-slate-400">
            Access Lost &amp; Found investigations and verified handover recovery.
          </p>
        </div>

        <div className="flex rounded-xl bg-navy-950 p-1 border border-slate-800" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'login'}
            onClick={() => setMode('login')}
            className={`flex-1 rounded-lg py-2 text-sm font-medium transition ${
              mode === 'login' ? 'bg-electric-600 text-white' : 'text-slate-400 hover:text-white'
            }`}
          >
            Sign In
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'register'}
            onClick={() => setMode('register')}
            className={`flex-1 rounded-lg py-2 text-sm font-medium transition ${
              mode === 'register' ? 'bg-electric-600 text-white' : 'text-slate-400 hover:text-white'
            }`}
          >
            Create Account
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === 'register' && (
            <>
              <div>
                <label htmlFor="auth-name" className="block text-xs font-medium text-slate-300 mb-1">
                  Full Name
                </label>
                <input
                  id="auth-name"
                  type="text"
                  required
                  minLength={2}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="input-field"
                  placeholder="Aarav Sharma"
                />
              </div>
              <div>
                <label htmlFor="auth-campus" className="block text-xs font-medium text-slate-300 mb-1">
                  Campus ID (optional)
                </label>
                <input
                  id="auth-campus"
                  type="text"
                  value={campusId}
                  onChange={(e) => setCampusId(e.target.value)}
                  className="input-field"
                  placeholder="STU-2026-099"
                />
              </div>
            </>
          )}

          <div>
            <label htmlFor="auth-email" className="block text-xs font-medium text-slate-300 mb-1">
              Campus Email
            </label>
            <input
              id="auth-email"
              type="email"
              required
              aria-invalid={Boolean(error)}
              aria-describedby={error ? 'auth-error' : undefined}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="input-field"
              placeholder="student@campus.edu"
            />
          </div>

          <div>
            <label htmlFor="auth-password" className="block text-xs font-medium text-slate-300 mb-1">
              Password
            </label>
            <input
              id="auth-password"
              type="password"
              required
              minLength={8}
              aria-invalid={Boolean(error)}
              aria-describedby={error ? 'auth-error' : undefined}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="input-field"
              placeholder="••••••••"
            />
          </div>

          <AlertBanner id="auth-error" variant="error" message={error} />

          <button type="submit" disabled={submitting} aria-busy={submitting} className="btn-primary w-full">
            {mode === 'login' ? (
              <>
                <KeyRound className="h-4 w-4" aria-hidden="true" />
                {submitting ? 'Signing In...' : 'Sign In'}
              </>
            ) : (
              <>
                <UserPlus className="h-4 w-4" aria-hidden="true" />
                {submitting ? 'Creating Account...' : 'Register Student Account'}
              </>
            )}
          </button>
        </form>

        <div className="space-y-3">
          <div className="relative flex items-center py-1">
            <div className="flex-grow border-t border-slate-800" />
            <span className="mx-3 shrink text-xs uppercase tracking-wider text-slate-400">or</span>
            <div className="flex-grow border-t border-slate-800" />
          </div>

          <GoogleSignInButton onCredential={handleGoogleCredential} onError={setError} />
        </div>
      </div>
    </main>
  );
};
