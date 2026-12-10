import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, getErrorMessage } from '../api/client';
import { AlertBanner } from '../components/AlertBanner';
import { PrivateCluesEditor, type ClueDraft } from '../components/PrivateCluesEditor';
import { ReportImageUpload } from '../components/ReportImageUpload';
import { ITEM_CATEGORIES } from '../constants';
import type { Report } from '../types';

export const ReportItemPage: React.FC<{ mode: 'lost' | 'found' }> = ({ mode }) => {
  const navigate = useNavigate();
  const [title, setTitle] = useState('');
  const [category, setCategory] = useState('backpack');
  const [description, setDescription] = useState('');
  const [locationName, setLocationName] = useState('Central Library');
  const [campusZone, setCampusZone] = useState('Academic North');
  const [occurredAt, setOccurredAt] = useState(() => new Date().toISOString().slice(0, 16));
  const [imageId, setImageId] = useState<string | null>(null);
  const [imageUrl, setImageUrl] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [clues, setClues] = useState<ClueDraft[]>([{ prompt_hint: '', expected_answer: '' }]);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleImageChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError('');
    setUploading(true);
    try {
      const form = new FormData();
      form.append('file', file);
      const res = await api.post<{ image_id: string; image_url: string }>('/api/reports/upload-image', form);
      setImageId(res.image_id);
      setImageUrl(res.image_url);
    } catch (err) {
      setError(getErrorMessage(err, 'Image upload failed'));
    } finally {
      setUploading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const validClues =
        mode === 'found' ? clues.filter((c) => c.prompt_hint.trim() && c.expected_answer.trim()) : [];
      const created = await api.post<Report>('/api/reports', {
        report_type: mode,
        title,
        category,
        description,
        location_name: locationName,
        campus_zone: campusZone || null,
        occurred_at: new Date(occurredAt).toISOString(),
        image_id: imageId,
        private_evidence: validClues,
      });

      if (mode === 'lost') {
        const inv = await api.post<{ id: string }>(`/api/investigations/run/${created.id}`);
        navigate(`/investigations/${inv.id}`);
      } else {
        navigate('/dashboard');
      }
    } catch (err) {
      setError(getErrorMessage(err, 'Failed to submit report'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="mx-auto max-w-3xl px-4 py-8 sm:px-6">
      <div className="glass-card p-6 sm:p-8 space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-white">
            {mode === 'lost' ? 'Report a Lost Item' : 'Report a Found Item'}
          </h1>
          <p className="text-sm text-slate-400">
            {mode === 'lost'
              ? 'Submitting immediately triggers our 8-agent AI investigation pipeline.'
              : 'Add private identifying clues that only the true owner would know. They are never shown publicly.'}
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="item-title" className="block text-xs font-medium text-slate-300 mb-1">
                Item Title
              </label>
              <input
                id="item-title"
                required
                minLength={3}
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="input-field"
                placeholder="e.g. Blue Backpack with Red Keychain"
              />
            </div>
            <div>
              <label htmlFor="item-category" className="block text-xs font-medium text-slate-300 mb-1">
                Category
              </label>
              <select
                id="item-category"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="input-field"
              >
                {ITEM_CATEGORIES.map((c) => (
                  <option key={c.value} value={c.value}>
                    {c.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="item-desc" className="block text-xs font-medium text-slate-300 mb-1">
              Detailed Description
            </label>
            <textarea
              id="item-desc"
              required
              minLength={5}
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="input-field"
              placeholder="Describe colour, brand, pockets, stickers, scratches, or accessories..."
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label htmlFor="item-location" className="block text-xs font-medium text-slate-300 mb-1">
                Campus Location
              </label>
              <input
                id="item-location"
                required
                value={locationName}
                onChange={(e) => setLocationName(e.target.value)}
                className="input-field"
              />
            </div>
            <div>
              <label htmlFor="item-zone" className="block text-xs font-medium text-slate-300 mb-1">
                Campus Zone
              </label>
              <input
                id="item-zone"
                value={campusZone}
                onChange={(e) => setCampusZone(e.target.value)}
                className="input-field"
              />
            </div>
            <div>
              <label htmlFor="item-time" className="block text-xs font-medium text-slate-300 mb-1">
                Date &amp; Time
              </label>
              <input
                id="item-time"
                type="datetime-local"
                required
                value={occurredAt}
                onChange={(e) => setOccurredAt(e.target.value)}
                className="input-field"
              />
            </div>
          </div>

          <ReportImageUpload uploading={uploading} imageUrl={imageUrl} onChange={handleImageChange} />

          {mode === 'found' && <PrivateCluesEditor clues={clues} onChange={setClues} />}

          <AlertBanner id="report-error" variant="error" message={error} />

          <button type="submit" disabled={submitting || uploading} aria-busy={submitting} className="btn-primary w-full">
            {submitting
              ? mode === 'lost'
                ? 'Submitting & Launching AI Investigation...'
                : 'Submitting Found Report...'
              : mode === 'lost'
              ? 'Submit Lost Report & Start AI Investigation'
              : 'Submit Found Report'}
          </button>
        </form>
      </div>
    </main>
  );
};
