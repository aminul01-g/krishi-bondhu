import { useState } from 'react';
import { studioApi } from '../../services/studioApi';
import { btnGhostCls, Card, EmptyState, ErrorBox, PageHeader, StatusBadge, useStudioData } from './ui';

const FILTERS = [
  { value: '', label: 'All' },
  { value: '?rating=down&status=open', label: 'Open problems' },
  { value: '?rating=down', label: 'All negative' },
  { value: '?rating=up', label: 'Helpful' },
  { value: '?status=resolved', label: 'Resolved' },
];

/**
 * Farmer feedback queue: what farmers rated, why, and which sources were
 * cited. Resolving an item is a curator acknowledgement, not an automatic
 * corpus change.
 */
export default function FeedbackPage() {
  const [filter, setFilter] = useState(FILTERS[1].value);
  const { data, error, reload } = useStudioData(() => studioApi.listFeedback(filter), [filter]);
  const [busyId, setBusyId] = useState('');
  const [actionError, setActionError] = useState('');

  const resolve = async (id) => {
    setBusyId(id);
    setActionError('');
    try {
      await studioApi.resolveFeedback(id);
      await reload();
    } catch (err) {
      setActionError(err.message);
    } finally {
      setBusyId('');
    }
  };

  const items = data?.feedback || [];

  return (
    <div>
      <PageHeader
        title="Farmer Feedback"
        subtitle="Ratings from the farmer assistant with the exact question, answer, reason and cited sources. Use this to find gaps in the knowledge bases."
      />
      <ErrorBox error={actionError || error} />
      <div className="mb-3 flex flex-wrap gap-1">
        {FILTERS.map((f) => (
          <button
            key={f.label}
            type="button"
            onClick={() => setFilter(f.value)}
            className={`rounded-full px-3 py-1 text-xs font-semibold ${filter === f.value ? 'bg-emerald-600 text-white' : 'bg-white text-slate-600 border border-slate-200 hover:bg-slate-50'}`}
          >
            {f.label}
          </button>
        ))}
      </div>
      {items.length === 0 && !error && (
        <EmptyState title="No feedback in this filter" hint="Farmers rate answers with thumbs up/down in the chat; those ratings appear here." />
      )}
      <div className="space-y-3">
        {items.map((item) => (
          <Card key={item.id}>
            <div className="flex flex-wrap items-center gap-2">
              <span className={`rounded-full px-2 py-0.5 text-xs font-bold ${item.rating === 'up' ? 'bg-emerald-100 text-emerald-800' : 'bg-red-100 text-red-800'}`}>
                {item.rating === 'up' ? 'Helpful' : 'Problem'}
              </span>
              {item.reason && <span className="rounded-full bg-amber-50 px-2 py-0.5 text-xs text-amber-800">{item.reason}</span>}
              <StatusBadge status={item.status} />
              <span className="text-xs text-slate-500">{item.created_at ? new Date(item.created_at).toLocaleString() : ''}</span>
              {item.status === 'open' && (
                <button type="button" className={`${btnGhostCls} ml-auto`} disabled={busyId === item.id} onClick={() => resolve(item.id)}>
                  {busyId === item.id ? 'Resolving…' : 'Mark resolved'}
                </button>
              )}
            </div>
            <p className="mt-2 text-sm font-medium text-slate-800">Q: {item.query}</p>
            {item.answer && <p className="mt-1 whitespace-pre-wrap text-sm text-slate-600">A: {item.answer}</p>}
            {item.comment && <p className="mt-1 text-sm italic text-slate-500">“{item.comment}”</p>}
            {(item.sources || []).length > 0 && (
              <div className="mt-2 flex flex-wrap gap-1">
                {item.sources.map((s, i) => (
                  <span key={i} className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
                    {s.title || s.chunk_id}{typeof s.score === 'number' ? ` · ${s.score.toFixed(3)}` : ''}
                  </span>
                ))}
              </div>
            )}
          </Card>
        ))}
      </div>
    </div>
  );
}
