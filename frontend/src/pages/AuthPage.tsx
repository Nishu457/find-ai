import React, { useState } from 'react';
import { KeyRound, Shield, UserPlus } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export const AuthPage: React.FC = () => {
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [campusId, setCampusId] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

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
      setError(err instanceof Error ? err.message : 'Authentication failed');
    } finally {
      setSubmitting(false);
    }
  };

  const quickLogin = async (demoEmail: string, demoPass: string) => {
    setError('');
    setSubmitting(true);
    try {
      const user = await login(demoEmail, demoPass);
      navigate(user.role === 'admin' ? '/admin' : '/dashboard');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Demo login failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="mx-auto max-w-md px-4 py-14">
      <div className="glass-card p-6 sm:p-8 space-y-6">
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
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="input-field"
              placeholder="••••••••"
            />
          </div>

          {error && (
            <div role="alert" className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
              {error}
            </div>
          )}

          <button type="submit" disabled={submitting} className="btn-primary w-full">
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

        <div className="border-t border-slate-800 pt-4 space-y-2.5">
          <p className="text-xs font-medium text-slate-400">Quick Demo Access (Seeded Accounts):</p>
          <div className="grid gap-2">
            <button
              type="button"
              disabled={submitting}
              onClick={() => quickLogin('student@campus.edu', 'StudentPass123!')}
              className="btn-secondary w-full justify-between text-xs"
            >
              <span>Student (Lost Reporter — Aarav)</span>
              <span className="text-electric-400">student@campus.edu</span>
            </button>
            <button
              type="button"
              disabled={submitting}
              onClick={() => quickLogin('finder@campus.edu', 'FinderPass123!')}
              className="btn-secondary w-full justify-between text-xs"
            >
              <span>Student (Found Reporter — Maya)</span>
              <span className="text-violet-400">finder@campus.edu</span>
            </button>
            <button
              type="button"
              disabled={submitting}
              onClick={() => quickLogin('admin@campus.edu', 'AdminPass123!')}
              className="btn-secondary w-full justify-between text-xs"
            >
              <span className="inline-flex items-center gap-1.5">
                <Shield className="h-3.5 w-3.5 text-violet-400" aria-hidden="true" />
                Campus Security Admin
              </span>
              <span className="text-emerald-400">admin@campus.edu</span>
            </button>
          </div>
        </div>
      </div>
    </main>
  );
};
