import React from 'react';
import { AlertCircle, CheckCircle2, Info } from 'lucide-react';

interface AlertBannerProps {
  variant?: 'error' | 'warning' | 'success';
  message: string;
  id?: string;
}

const STYLES = {
  error: 'border-rose-500/40 bg-rose-500/10 text-rose-200',
  warning: 'border-amber-500/40 bg-amber-500/10 text-amber-200',
  success: 'border-emerald-500/40 bg-emerald-500/10 text-emerald-200',
};

export const AlertBanner: React.FC<AlertBannerProps> = ({ variant = 'error', message, id }) => {
  if (!message) return null;
  const Icon = variant === 'success' ? CheckCircle2 : variant === 'warning' ? Info : AlertCircle;
  return (
    <div
      id={id}
      role={variant === 'error' ? 'alert' : 'status'}
      aria-live="polite"
      className={`flex items-start gap-2.5 rounded-xl border p-3 text-xs ${STYLES[variant]}`}
    >
      <Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <span>{message}</span>
    </div>
  );
};
