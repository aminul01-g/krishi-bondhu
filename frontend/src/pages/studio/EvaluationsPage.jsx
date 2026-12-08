import { useEffect, useState } from 'react';
import { studioApi } from '../../services/studioApi';
import { btnCls, btnGhostCls, Card, EmptyState, ErrorBox, Field, inputCls, PageHeader, StatusBadge, useStudioData } from './ui';

export default function EvaluationsPage() {
  const { data, error, reload } = useStudioData(async () => {
    const [datasets, runs, cfgs] = await Promise.all([studioApi.listDatasets(), studioApi.listRuns(), studioApi.listRagConfigs()]);
    return { datasets: datasets.datasets || [], definitions: datasets.metric_definitions || {}, runs: runs.runs || [], configs: cfgs.rag_configurations || [] };
  });
  const [formError, setFormError] = useState('');
  const [busy, setBusy] = useState(false);
  const [datasetName, setDatasetName] = useState('');
  const [selectedDataset, setSelectedDataset] = useState('');
  const [items, setItems] = useState([]);
  const [itemForm, setItemForm] = useState({ question: '', reference_answer: '', expected_document_ids: '' });
  const [runForm, setRunForm] = useState({ rag_config_id: '' });

  // B-06 (found in live local testing): runs execute async in the worker;
  // without polling the list kept showing "running" long after completion.
  // Poll only while at least one run is active.
  const hasActiveRun = (data?.runs || []).some((r) => ['pending', 'running', 'queued'].includes(r.status));
  useEffect(() => {
    if (!hasActiveRun) return undefined;
    const id = setInterval(() => { reload(); }, 3000);
    return () => clearInterval(id);
  }, [hasActiveRun, reload]);

  const guard = async (fn) => {
    setBusy(true); setFormError('');
    try { await fn(); await reload(); } catch (err) { setFormError(err.message); } finally { setBusy(false); }
  };

  const loadItems = async (datasetId) => {
    setSelectedDataset(datasetId);
    try { const res = await studioApi.listItems(datasetId); setItems(res.items || []); }
    catch (err) { setFormError(err.message); }
  };

  const addItem = (e) => {
    e.preventDefault();
    guard(async () => {
      await studioApi.createItem(selectedDataset, {
        question: itemForm.question, reference_answer: itemForm.reference_answer || undefined,
        expected_document_ids: itemForm.expected_document_ids.split(',').map((s) => s.trim()).filter(Boolean),
      });
      setItemForm({ question: '', reference_answer: '', expected_document_ids: '' });
      await loadItems(selectedDataset);
    });
  };

  return (
    <div>
      <PageHeader title="Evaluation & Experiments" subtitle="Deterministic retrieval metrics (hit rate, Recall@K, Precision@K, MRR) plus clearly-labeled answer proxies. No LLM-judge numbers are invented — generation proxies are token-overlap checks, named as such." actions={<button type="button" className={btnGhostCls} onClick={reload}>Refresh runs</button>} />
      <ErrorBox error={formError || error} />
      <div className="grid gap-4 xl:grid-cols-2">
        <Card>
          <h2 className="mb-2 font-semibold">Datasets</h2>
          <form onSubmit={(e) => { e.preventDefault(); guard(async () => { await studioApi.createDataset(datasetName); setDatasetName(''); }); }} className="mb-3 flex gap-2">
            <input required className={inputCls} value={datasetName} onChange={(e) => setDatasetName(e.target.value)} placeholder="New dataset name" />
            <button className={btnCls} disabled={busy}>Create</button>
          </form>
          <button type="button" className={`${btnGhostCls} mb-3 w-full`} disabled={busy}
            onClick={() => guard(async () => { await studioApi.seedBengaliDataset(); })}>
            Seed Bengali/English Bangladesh agriculture dataset (20 realistic items)
          </button>
          {(data?.datasets || []).map((d) => (
            <button key={d.id} type="button" onClick={() => loadItems(d.id)} className={`mb-1 block w-full rounded-lg px-3 py-2 text-left text-sm ${selectedDataset === d.id ? 'bg-emerald-50 font-semibold dark:bg-emerald-950' : 'hover:bg-slate-50 dark:hover:bg-slate-800'}`}>
              {d.name} <span className="text-slate-400">· {d.item_count ?? 0} items</span>
            </button>
          ))}
          {selectedDataset && (
            <div className="mt-3 border-t border-slate-100 pt-3 dark:border-slate-800">
              <h3 className="mb-2 text-sm font-semibold">Items</h3>
              {items.map((i) => <p key={i.id} className="mb-1 text-sm text-slate-600 dark:text-slate-300">Q: {i.question}</p>)}
              <form onSubmit={addItem} className="mt-2 space-y-2">
                <Field label="Question"><input required className={inputCls} value={itemForm.question} onChange={(e) => setItemForm({ ...itemForm, question: e.target.value })} /></Field>
                <Field label="Reference answer"><textarea rows={2} className={inputCls} value={itemForm.reference_answer} onChange={(e) => setItemForm({ ...itemForm, reference_answer: e.target.value })} /></Field>
                <Field label="Expected document ids (comma separated)" hint="From document detail pages / Knowledge API."><input className={inputCls} value={itemForm.expected_document_ids} onChange={(e) => setItemForm({ ...itemForm, expected_document_ids: e.target.value })} /></Field>
                <button className={btnCls} disabled={busy}>Add item</button>
              </form>
            </div>
          )}
        </Card>
        <Card>
          <h2 className="mb-2 font-semibold">Run evaluation</h2>
          <p className="mb-2 text-xs text-slate-500">Runs execute in the background worker with a full config snapshot (dataset, KBs, method, models, timestamp on the run record).</p>
          <form onSubmit={(e) => { e.preventDefault(); guard(() => studioApi.createRun(selectedDataset, { rag_config_id: runForm.rag_config_id || undefined })); }} className="space-y-2">
            <Field label="Dataset"><select required className={inputCls} value={selectedDataset} onChange={(e) => loadItems(e.target.value)}><option value="">Select…</option>{(data?.datasets || []).map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select></Field>
            <Field label="RAG configuration"><select className={inputCls} value={runForm.rag_config_id} onChange={(e) => setRunForm({ rag_config_id: e.target.value })}><option value="">Defaults (all KBs)</option>{(data?.configs || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></Field>
            <button className={btnCls} disabled={busy || !selectedDataset}>Start run</button>
          </form>
          <h3 className="mb-1 mt-4 text-sm font-semibold">Metric definitions</h3>
          {Object.entries(data?.definitions || {}).map(([k, v]) => <p key={k} className="text-xs text-slate-500"><span className="font-medium text-slate-700 dark:text-slate-200">{k}:</span> {v}</p>)}
        </Card>
      </div>
      <h2 className="mb-2 mt-6 font-semibold">Runs & experiments</h2>
      {(data?.runs || []).length === 0 && <EmptyState title="No evaluation runs yet" />}
      <div className="space-y-2">
        {(data?.runs || []).map((r) => (
          <Card key={r.id}>
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={r.status} />
              <span className="text-sm text-slate-500">{r.created_at ? new Date(r.created_at).toLocaleString() : ''}</span>
              <span className="text-xs text-slate-400">run {r.id.slice(0, 8)} · method {r.config_snapshot?.retrieval_method}</span>
            </div>
            {r.error && <p className="mt-1 text-sm text-red-600">{r.error}</p>}
            {r.metrics && (
              <div className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1 text-sm md:grid-cols-4">
                {['retrieval_hit_rate', 'recall_at_k', 'precision_at_k', 'mean_reciprocal_rank', 'mean_ndcg_at_k', 'citation_presence_rate', 'answer_context_overlap_proxy', 'answer_reference_overlap_proxy', 'avg_latency_ms'].map((k) => (
                  <p key={k}>{k}: <span className="font-medium">{typeof r.metrics[k] === 'number' ? r.metrics[k].toFixed(4) : (r.metrics[k] ?? '—')}</span></p>
                ))}
                <p>tokens reported: {r.metrics.total_prompt_tokens_reported ?? 'none reported'}</p>
              </div>
            )}
          </Card>
        ))}
      </div>
    </div>
  );
}
