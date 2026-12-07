import { useState } from 'react';
import { studioApi } from '../../services/studioApi';
import { btnCls, Card, EmptyState, ErrorBox, Field, inputCls, PageHeader, useStudioData } from './ui';

export default function RetrievalExplorerPage() {
  const { data, error } = useStudioData(async () => {
    const [cfgs, kbs] = await Promise.all([studioApi.listRagConfigs(), studioApi.listKBs()]);
    return { configs: cfgs.rag_configurations || [], kbs: kbs.knowledge_bases || [] };
  });
  const [formError, setFormError] = useState('');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [form, setForm] = useState({ query: '', rag_config_id: '', method: '', top_k: '', kbIds: [], rewrite: false });

  const toggleKb = (id) => setForm((f) => ({ ...f, kbIds: f.kbIds.includes(id) ? f.kbIds.filter((x) => x !== id) : [...f.kbIds, id] }));

  const run = async (e) => {
    e.preventDefault();
    setBusy(true); setFormError(''); setResult(null);
    try {
      const res = await studioApi.retrieve({
        query: form.query,
        rag_config_id: form.rag_config_id || undefined,
        method: form.method || undefined,
        top_k: form.top_k ? Number(form.top_k) : undefined,
        knowledge_base_ids: form.kbIds.length ? form.kbIds : undefined,
        query_rewriting: form.rewrite,
      });
      setResult(res);
    } catch (err) {
      setFormError(err.message);
    } finally { setBusy(false); }
  };

  return (
    <div>
      <PageHeader title="Retrieval Explorer" subtitle="Inspect exactly what retrieval returns for a query — original/rewritten query, chunks, documents and measured scores. Nothing here is simulated." />
      <ErrorBox error={formError || error} />
      <Card className="mb-4">
        <form onSubmit={run} className="grid gap-3 md:grid-cols-[1fr_220px_160px_120px_auto] md:items-end">
          <Field label="Query"><input required className={inputCls} value={form.query} onChange={(e) => setForm({ ...form, query: e.target.value })} placeholder="stem borer dead heart" /></Field>
          <Field label="Saved configuration">
            <select className={inputCls} value={form.rag_config_id} onChange={(e) => setForm({ ...form, rag_config_id: e.target.value })}>
              <option value="">Ad-hoc (defaults / picks below)</option>
              {(data?.configs || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </Field>
          <Field label="Method override">
            <select className={inputCls} value={form.method} onChange={(e) => setForm({ ...form, method: e.target.value })}>
              <option value="">configuration default</option><option value="hybrid">hybrid</option><option value="dense">dense</option><option value="bm25">bm25</option><option value="keyword">keyword</option>
            </select>
          </Field>
          <Field label="Top-K"><input type="number" min="1" max="50" className={inputCls} value={form.top_k} onChange={(e) => setForm({ ...form, top_k: e.target.value })} placeholder="config" /></Field>
          <button className={btnCls} disabled={busy}>{busy ? 'Searching…' : 'Retrieve'}</button>
        </form>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <span className="text-xs font-semibold uppercase text-slate-500">KB override:</span>
          {(data?.kbs || []).map((kb) => (
            <label key={kb.id} className="flex items-center gap-1 text-sm"><input type="checkbox" checked={form.kbIds.includes(kb.id)} onChange={() => toggleKb(kb.id)} />{kb.name}</label>
          ))}
          <label className="flex items-center gap-1 text-sm"><input type="checkbox" checked={form.rewrite} onChange={(e) => setForm({ ...form, rewrite: e.target.checked })} />Rewrite query</label>
        </div>
      </Card>

      {result && (
        <div className="space-y-4">
          <Card>
            <p className="text-sm"><span className="font-semibold">Query:</span> {result.query}</p>
            {(result.rewritten_queries || []).map((q) => <p key={q} className="text-sm text-slate-500"><span className="font-semibold">Rewritten:</span> {q}</p>)}
            <p className="mt-1 text-xs text-slate-500">Effective method: {result.method}{result.requested_method !== result.method ? ` (requested ${result.requested_method})` : ''} · reranked: {String(result.reranked)}</p>
            {(result.stages || []).map((s, i) => (
              <p key={i} className="text-xs text-slate-500">Stage {s.name}: {s.status} · {s.duration_ms}ms {s.detail ? `— ${s.detail}` : ''}</p>
            ))}
          </Card>
          {(result.results || []).length === 0 && <EmptyState title="No chunks retrieved" hint="Try a different query/method, or check that documents finished indexing." />}
          {(result.results || []).map((r) => (
            <Card key={r.chunk_id}>
              <div className="flex flex-wrap items-baseline gap-2">
                <span className="font-bold text-emerald-700 dark:text-emerald-300">[{r.index}] {r.document_title || 'Document'}</span>
                <span className="text-xs text-slate-500">score {r.score}</span>
                {r.dense_score !== null && <span className="text-xs text-slate-500">dense {r.dense_score}</span>}
                {r.bm25_score !== null && <span className="text-xs text-slate-500">bm25 {r.bm25_score}</span>}
                {r.rerank_score !== null && <span className="text-xs text-slate-500">rerank {r.rerank_score}</span>}
                <span className="text-xs text-slate-400">{r.method} · chunk {r.chunk_id.slice(0, 8)}</span>
              </div>
              <p className="mt-2 whitespace-pre-wrap text-sm text-slate-700 dark:text-slate-200">{r.text}</p>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
