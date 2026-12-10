import React from 'react';
import { ArrowRight, Bot, Eye, Lock, Search, ShieldCheck, Sparkles } from 'lucide-react';
import { Link } from 'react-router-dom';

export const LandingPage: React.FC = () => {
  return (
    <main className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:py-20">
      <section className="relative overflow-hidden rounded-3xl border border-slate-800 bg-gradient-to-br from-navy-900 via-navy-950 to-navy-900 p-8 sm:p-14">
        <div className="max-w-3xl space-y-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-electric-500/30 bg-electric-500/10 px-3.5 py-1 text-xs font-semibold text-electric-400">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            PromptWars AI • Multi-Agent Campus Recovery
          </div>
          <h1 className="text-4xl font-extrabold tracking-tight text-white sm:text-6xl">
            Lost Something?{' '}
            <span className="bg-gradient-to-r from-electric-400 to-violet-400 bg-clip-text text-transparent">
              Let AI Find It.
            </span>
          </h1>
          <p className="text-lg text-slate-300 leading-relaxed">
            FINDR AI is an autonomous Lost &amp; Found Detective. Eight specialized AI agents inspect
            uploaded photos, compare campus locations and timestamps, verify private ownership clues,
            and coordinate secure administrator-approved handovers.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <Link to="/auth" className="btn-primary text-base px-6 py-3">
              Launch Investigation Console
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
            <Link to="/auth?demo=1" className="btn-secondary text-base px-6 py-3">
              Try Demo Accounts
            </Link>
          </div>
        </div>
      </section>

      <section className="mt-14 grid gap-6 md:grid-cols-2 lg:grid-cols-4" aria-label="Core capabilities">
        {[
          {
            icon: Eye,
            title: 'Visual Intelligence',
            desc: 'Extracts colour, brand, pockets, scratches, and keychains; compares candidates side by side without hallucinating.',
          },
          {
            icon: Bot,
            title: '8-Agent Orchestration',
            desc: 'Investigator, Visual, Matching, Location, Time, Verification, Notification, and Recovery agents collaborate concurrently.',
          },
          {
            icon: Lock,
            title: 'Secret Ownership Gate',
            desc: 'Private finder clues never leak to public APIs. Deterministic backend validation blocks fraudulent claims.',
          },
          {
            icon: ShieldCheck,
            title: 'Admin-Controlled Handover',
            desc: 'Controlled state transitions from REPORTED to RECOVERED with full audit trails and campus security sign-off.',
          },
        ].map((f) => (
          <div key={f.title} className="glass-card p-6 space-y-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-electric-500/15 text-electric-400">
              <f.icon className="h-5 w-5" aria-hidden="true" />
            </div>
            <h2 className="text-base font-bold text-white">{f.title}</h2>
            <p className="text-sm text-slate-300 leading-relaxed">{f.desc}</p>
          </div>
        ))}
      </section>

      <section className="mt-14 glass-card p-6 sm:p-8 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div className="space-y-1">
          <h2 className="text-lg font-bold text-white flex items-center gap-2">
            <Search className="h-5 w-5 text-violet-400" aria-hidden="true" />
            Built for Real Campus Workflows
          </h2>
          <p className="text-sm text-slate-300">
            Includes pre-seeded Scenarios A (Backpack match), B (False wallet match prevention), and C (Multi-laptop disambiguation).
          </p>
        </div>
        <Link to="/auth" className="btn-primary shrink-0">
          Get Started
        </Link>
      </section>
    </main>
  );
};
