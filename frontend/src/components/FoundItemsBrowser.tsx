import React from 'react';
import { Search } from 'lucide-react';
import { ITEM_CATEGORIES } from '../constants';
import { StatusBadge } from './StatusBadge';
import type { Report } from '../types';

interface FoundItemsBrowserProps {
  items: Report[];
  query: string;
  category: string;
  onQueryChange: (val: string) => void;
  onCategoryChange: (val: string) => void;
  onSearch: (e: React.FormEvent) => void;
}

export const FoundItemsBrowser: React.FC<FoundItemsBrowserProps> = ({
  items,
  query,
  category,
  onQueryChange,
  onCategoryChange,
  onSearch,
}) => (
  <section className="glass-card p-6 space-y-4">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <Search className="h-4 w-4 text-[#D4F53C]" aria-hidden="true" />
          Browse Campus Found Items
        </h2>
        <p className="text-xs text-slate-400">
          Search public found reports across campus (private ownership clues remain hidden).
        </p>
      </div>
      <form onSubmit={onSearch} className="flex flex-wrap gap-2">
        <label htmlFor="found-search-q" className="sr-only">
          Search found items
        </label>
        <input
          id="found-search-q"
          type="search"
          placeholder="Search keyword or location..."
          value={query}
          onChange={(e) => onQueryChange(e.target.value)}
          className="input-field w-48 py-1.5 text-xs"
        />
        <label htmlFor="found-search-cat" className="sr-only">
          Filter by category
        </label>
        <select
          id="found-search-cat"
          value={category}
          onChange={(e) => onCategoryChange(e.target.value)}
          className="input-field w-36 py-1.5 text-xs"
        >
          <option value="">All Categories</option>
          {ITEM_CATEGORIES.map((c) => (
            <option key={c.value} value={c.value}>
              {c.label}
            </option>
          ))}
        </select>
        <button type="submit" className="btn-secondary py-1.5 text-xs">
          Filter
        </button>
      </form>
    </div>

    {items.length === 0 ? (
      <p className="text-xs text-slate-400">No found items match the current filter.</p>
    ) : (
      <div className="grid gap-3 md:grid-cols-3">
        {items.map((item) => (
          <article key={item.id} className="rounded-xl border border-slate-800 bg-navy-950/70 p-4 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[11px] font-semibold uppercase text-electric-400">{item.category}</span>
              <StatusBadge status={item.status} />
            </div>
            <h3 className="text-sm font-semibold text-white">{item.title}</h3>
            <p className="text-xs text-slate-300 line-clamp-2">{item.description}</p>
            <p className="text-[11px] text-slate-400">
              {item.location_name} {item.campus_zone ? `(${item.campus_zone})` : ''}
            </p>
          </article>
        ))}
      </div>
    )}
  </section>
);
