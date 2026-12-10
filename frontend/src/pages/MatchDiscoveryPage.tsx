import React, { useEffect, useState } from 'react';
import { Eye, KeyRound, Sparkles } from 'lucide-react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import { FoundItemsBrowser } from '../components/FoundItemsBrowser';
import type { Investigation, Report } from '../types';

export const MatchDiscoveryPage: React.FC = () => {
  const [investigations, setInvestigations] = useState<Investigation[]>([]);
  const [foundItems, setFoundItems] = useState<Report[]>([]);
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState('');
  const [loading, setLoading] = useState(true);

  const loadFound = async (searchQ: string, searchCat: string) => {
    const params = new URLSearchParams({ report_type: 'found', limit: '20' });
    if (searchQ.trim()) params.set('q', searchQ.trim());
    if (searchCat) params.set('category', searchCat);
    const res = await api.get<{ items: Report[] }>(`/api/reports?${params.toString()}`);
    setFoundItems(res.items);
  };

  useEffect(() => {
    Promise.all([
      api.get<{ items: Investigation[] }>('/api/investigations?limit=30').then((r) => setInvestigations(r.items)),
      loadFound('', ''),
    ]).finally(() => setLoading(false));
  }, []);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    await loadFound(query, category);
  };

  return (
    <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2">
          <Sparkles className="h-6 w-6 text-electric-400" aria-hidden="true" />
          AI Match Discovery
        </h1>
        <p className="text-sm text-slate-400">
          Ranked found-item candidates across your investigations and live search across campus found reports.
        </p>
      </div>

      {loading ? (
        <div className="glass-card p-8 text-center text-sm text-slate-400">Loading match results...</div>
      ) : (
        <>
          {investigations.length === 0 ? (
            <div className="glass-card p-8 text-center text-sm text-slate-400">
              No investigations yet. Submit a lost report or run an investigation from your dashboard.
            </div>
          ) : (
            <div className="space-y-6">
              {investigations.map((inv) => (
                <section key={inv.id} className="glass-card p-6 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
                    <div>
                      <h2 className="text-lg font-bold text-white">{inv.lost_report.title}</h2>
                      <p className="text-xs text-slate-400">{inv.summary}</p>
                    </div>
                    <Link to={`/investigations/${inv.id}`} className="btn-secondary text-xs">
                      View Agent Room
                    </Link>
                  </div>

                  {inv.candidates.length === 0 ? (
                    <p className="text-sm text-slate-400">No found-item candidates discovered yet.</p>
                  ) : (
                    <div className="grid gap-4 md:grid-cols-2">
                      {inv.candidates.map((cand) => (
                        <div key={cand.found_report_id} className="rounded-xl border border-slate-800 bg-navy-950/70 p-4 space-y-3">
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <h3 className="font-semibold text-white">{cand.found_report.title}</h3>
                              <p className="text-xs text-slate-400">{cand.found_report.location_name}</p>
                            </div>
                            <div className="text-right">
                              <span className="text-xl font-extrabold text-electric-400">
                                {cand.score_breakdown.final_score}%
                              </span>
                              <p className="text-[11px] text-slate-300">{cand.score_breakdown.classification}</p>
                            </div>
                          </div>

                          <div className="grid grid-cols-5 gap-1.5 text-center text-[10px]">
                            {[
                              ['Visual', cand.score_breakdown.visual_score],
                              ['Desc', cand.score_breakdown.description_score],
                              ['Cat', cand.score_breakdown.category_score],
                              ['Loc', cand.score_breakdown.location_score],
                              ['Time', cand.score_breakdown.time_score],
                            ].map(([lbl, val]) => (
                              <div key={String(lbl)} className="rounded bg-navy-900 p-1.5 border border-slate-800">
                                <div className="text-slate-400">{lbl}</div>
                                <div className="font-bold text-white">{val}%</div>
                              </div>
                            ))}
                          </div>

                          {cand.conflicting_evidence.length > 0 && (
                            <div className="rounded-lg bg-rose-500/10 border border-rose-500/30 p-2 text-xs text-rose-200">
                              Conflict: {cand.conflicting_evidence[0]}
                            </div>
                          )}

                          <div className="flex flex-wrap gap-2 pt-1">
                            <Link to={`/compare/${inv.id}/${cand.found_report_id}`} className="btn-secondary flex-1 text-xs">
                              <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                              Compare Visuals
                            </Link>
                            <Link to={`/verify/${inv.id}/${cand.found_report_id}`} className="btn-primary flex-1 text-xs">
                              <KeyRound className="h-3.5 w-3.5" aria-hidden="true" />
                              Verify Ownership
                            </Link>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </section>
              ))}
            </div>
          )}

          <FoundItemsBrowser
            items={foundItems}
            query={query}
            category={category}
            onQueryChange={setQuery}
            onCategoryChange={setCategory}
            onSearch={handleSearch}
          />
        </>
      )}
    </main>
  );
};
