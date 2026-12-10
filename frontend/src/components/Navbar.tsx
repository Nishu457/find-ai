import React from 'react';
import { Bell, CheckCircle2, Cpu, LogOut, Search, Shield, Sparkles } from 'lucide-react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { useNotifications } from '../context/NotificationContext';

export const Navbar: React.FC = () => {
  const { user, logout } = useAuth();
  const { unreadCount } = useNotifications();
  const location = useLocation();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/');
  };

  const navLink = (to: string, label: string) => {
    const active = location.pathname === to || (to !== '/' && location.pathname.startsWith(to));
    return (
      <Link
        to={to}
        className={`rounded-lg px-3 py-1.5 text-sm font-medium transition ${
          active
            ? 'bg-electric-600/20 text-electric-400 border border-electric-500/30'
            : 'text-slate-300 hover:text-white hover:bg-navy-800'
        }`}
      >
        {label}
      </Link>
    );
  };

  return (
    <header className="sticky top-0 z-40 border-b border-slate-800/80 bg-navy-950/90 backdrop-blur-md">
      <nav aria-label="Main navigation" className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
        <Link to="/" className="flex items-center gap-2.5 text-white">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-[#0B1A5C] via-[#2F5BFF] to-[#D4F53C] shadow-lg shadow-[#2F5BFF]/30">
            <Sparkles className="h-5 w-5 text-white" aria-hidden="true" />
          </div>
          <div>
            <span className="text-base font-bold tracking-tight">FINDR AI</span>
            <span className="hidden sm:block text-[10px] uppercase tracking-widest text-slate-400">
              Lost &amp; Found Detective
            </span>
          </div>
        </Link>

        {user ? (
          <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
            {navLink('/dashboard', 'Dashboard')}
            {navLink('/report/lost', 'Report Lost')}
            {navLink('/report/found', 'Report Found')}
            {navLink('/matches', 'AI Matches')}
            {navLink('/recovery', 'Recovery')}
            {user.role === 'admin' && (
              <Link
                to="/admin"
                className="inline-flex items-center gap-1 rounded-lg bg-[#D4F53C]/15 border border-[#D4F53C]/40 px-3 py-1.5 text-sm font-medium text-[#D4F53C] hover:bg-[#D4F53C]/25"
              >
                <Shield className="h-3.5 w-3.5" aria-hidden="true" />
                Admin
              </Link>
            )}
            <Link
              to="/notifications"
              aria-label={`Notifications (${unreadCount} unread)`}
              className="relative rounded-lg p-2 text-slate-300 hover:bg-navy-800 hover:text-white"
            >
              <Bell className="h-5 w-5" aria-hidden="true" />
              {unreadCount > 0 && (
                <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-electric-500 px-1 text-[10px] font-bold text-white">
                  {unreadCount}
                </span>
              )}
            </Link>
            <div className="hidden md:flex items-center gap-2 pl-2 border-l border-slate-800">
              <span className="text-xs text-slate-400">
                {user.name} <span className="text-electric-400">({user.role})</span>
              </span>
              <button
                type="button"
                onClick={handleLogout}
                aria-label="Log out"
                className="rounded-lg p-2 text-slate-400 hover:bg-navy-800 hover:text-white"
              >
                <LogOut className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
          </div>
        ) : (
          <div className="flex items-center gap-3">
            <Link to="/auth" className="btn-primary">
              <Search className="h-4 w-4" aria-hidden="true" />
              Sign In / Launch App
            </Link>
          </div>
        )}
      </nav>
    </header>
  );
};

export const AgentBadge: React.FC<{ label: string }> = ({ label }) => (
  <span className="inline-flex items-center gap-1.5 rounded-lg bg-navy-800 border border-slate-700 px-2.5 py-1 text-xs text-slate-200">
    <Cpu className="h-3.5 w-3.5 text-electric-400" aria-hidden="true" />
    {label}
  </span>
);

export const VerifiedPill: React.FC = () => (
  <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-400">
    <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" /> Verified
  </span>
);
