import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { studioApi } from '../../services/studioApi';
import { btnCls, btnGhostCls, Card, EmptyState, ErrorBox, Field, formatTokenUsage, inputCls, PageHeader, StatusBadge, useStudioData } from './ui';

export default function TracesPage() {
  const [params] = useSearchParams();
  const initialTrace = params.get('trace') || '';
  const { data, error, reload } = useStudioData(() => studioApi.listTraces(''));
  const [filter, setFilter] = useState({ operation: '', status: '', q: '' });
  const [rows, setRows] = useState(null);
  const [selected, setSelected] = useState(null);
  const [formError, setFormError] = useState('');
  const [purgeDays, setPurgeDays] = useState(90);

  useEffect(() => {
    // Deep link (?trace=<id>): fetch the trace detail to open it. Previously
    // this stored the raw id string, which the detail panel (object check)
    // silently ignored, so trace links from the Playground did nothing.
    if (!initialTrace) return undefined;
    let cancelled = false;
    studioApi.getTrace(initialTrace)
      .then((trace) => { if (!cancelled) setSelected(trace); })
      .catch((err) => { if (!cancelled) setFormError(err.message); });
    return () => { cancelled = true; };
  }, [initialTrace]);

  const traces = rows || data?.traces || [];

  const applyFilters = async (e) => {
    e.preventDefault();
    const qs = new URLSearchParams();
    if (filter.operation) qs.set('operation', filter.operation); // server param name matches API
    if (filter.status) qs.set('status', filter.status);
    if (filter.q) qs.set('q', filter.q);
    try {
      const res = await studioApi.listTraces(`&${qs.toString()}`);
      setRows(res.traces || []);
    } catch (err) { setFormError(err.message); }
  };

  const openTrace = async (id) => {
    try { setSelected(await studioApi.getTrace(id)); }
    catch (err) { setFormError(err.message); }
  };

  return (
    <div>
      <PageHeader title="AI Trace Explorer" subtitle="Every playground/agent/evaluation/workflow run records measured stage timings, retrieval results and provider-reported token usage. Secrets and excessive content are not stored." actions={<button type="button" className={btnGhostCls} onClick={() => { setRows(null); reload(); }}>Refresh</button>} />
      <ErrorBox error={formError || error} />
      <Card className="mb-4">
        <form onSubmit={applyFilters} className="grid gap-3 md:grid-cols-[200px_160px_1fr_auto]">
          <Field label="Operation">
            <select className={inputCls} value={filter.operation} onChange={(e) => setFilter({ ...filter, operation: e.target.value })}>
              <option value="">all</option><option value="chat">chat</option><option value="agent">agent</option><option value="compare">compare</option><option value="evaluation">evaluation</option><option value="workflow">workflow</option>
            </select>
          </Field>
          <Field label="Status">
            <select className={inputCls} value={filter.status} onChange={(e) => setFilter({ ...filter, status: e.target.value })}>
              <option value="">all</option><option value="ok">ok</option><option value="failed">failed</option>
            </select>
          </Field>
          <Field label="Search query text"><input className={inputCls} value={filter.q} onChange={(e) => setFilter({ ...filter, q: e.target.value })} /></Field>
          <button className={`${btnCls} self-end`} type="submit">Filter</button>
        </form>
        <div className="mt-3 flex flex-wrap items-center gap-2 text-sm">
          <span className="text-slate-500">Retention purge:</span>
          <input type="number" min="1" className="w-24 rounded-lg border border-slate-300 px-2 py-1 dark:border-slate-600 dark:bg-slate-800" value={purgeDays} onChange={(e) => setPurgeDays(e.target.value)} />
          <span className="text-slate-500">days</span>
          <button type="button" className={btnGhostCls} onClick={async () => { if (window.confirm(`Delete traces older than ${purgeDays} days?`)) { const r = await studioApi.purgeTraces(Number(purgeDays)); setFormError(''); reload(); setRows(null); window.alert(`Purged ${r.deleted} trace(s)`); } }}>Purge old traces</button>
        </div>
      </Card>

      {selected && typeof selected === 'object' && (
        <Card className="mb-4">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="font-semibold">Trace {selected.id.slice(0, 12)}…</h2>
            <StatusBadge status={selected.status} />
            <span className="text-sm text-slate-500">{selected.operation} · {selected.provider_type || ''} {selected.model_id || ''} · {selected.latency_ms ?? '—'}ms</span>
            <button type="button" className={`${btnGhostCls} ml-auto`} onClick={() => setSelected(null)}>Close</button>
          </div>
          <p className="mt-2 text-sm"><span className="font-medium">Query:</span> {selected.query}</p>
          {selected.error && <p className="mt-1 text-sm text-red-600 dark:text-red-300">{selected.error}</p>}
          <p className="mt-1 text-sm text-slate-500">Tokens (provider-reported): {formatTokenUsage(selected.token_usage)}</p>
          <h3 className="mt-3 text-sm font-semibold">Stages</h3>
          {(selected.stages || []).map((s, i) => <p key={i} className="text-sm text-slate-600 dark:text-slate-300">{s.name}: {s.status} · {s.duration_ms}ms {s.detail ? `— ${s.detail}` : ''}</p>)}
          <h3 className="mt-3 text-sm font-semibold">Retrieved (actual)</h3>
          {(selected.retrieved || []).length === 0 && <p className="text-sm text-slate-500">None recorded.</p>}
          {(selected.retrieved || []).map((r) => <p key={r.chunk_id} className="text-sm text-slate-600 dark:text-slate-300">[{r.index}] {r.document_title} — score {r.score}: <span className="line-clamp-2">{r.snippet}</span></p>)}
        </Card>
      )}

      {traces.length === 0 && <EmptyState title="No traces found" hint="Run a playground chat, comparison, evaluation or workflow first." />}
      <div className="space-y-2">
        {traces.map((t) => (
          <button key={t.id} type="button" onClick={() => openTrace(t.id)} className="block w-full text-left">
            <Card>
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge status={t.status} />
                <span className="font-medium">{t.operation}</span>
                <span className="text-xs text-slate-500">{t.model_id || ''} · {t.latency_ms ?? '—'}ms · {t.created_at ? new Date(t.created_at).toLocaleString() : ''}</span>
              </div>
              <p className="mt-1 line-clamp-1 text-sm text-slate-600 dark:text-slate-300">{t.query}</p>
              {t.error && <p className="line-clamp-1 text-xs text-red-600 dark:text-red-300">{t.error}</p>}
            </Card>
          </button>
        ))}
      </div>
    </div>
  );
}
