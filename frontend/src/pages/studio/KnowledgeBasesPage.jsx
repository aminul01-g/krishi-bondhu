import { useState } from 'react';
import { Link } from 'react-router-dom';
import { studioApi } from '../../services/studioApi';
import { btnCls, btnDangerCls, btnGhostCls, Card, EmptyState, ErrorBox, Field, inputCls, PageHeader, useStudioData } from './ui';

export default function KnowledgeBasesPage() {
  const { data, error, reload } = useStudioData(async () => {
    const [kbs, models] = await Promise.all([studioApi.listKBs(), studioApi.listModels('embedding')]);
    return { kbs: kbs.knowledge_bases || [], embeddingModels: models.models || [] };
  });
  const [formError, setFormError] = useState('');
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({ name: '', description: '', embedding_model_config_id: '', strategy: 'recursive', chunk_size: 600, overlap: 150, tags: '', cropTags: '', region: '', season: '', authority: '', trustLevel: 'community' });

  const guard = async (fn) => {
    setBusy(true); setFormError('');
    try { await fn(); await reload(); } catch (err) { setFormError(err.message); } finally { setBusy(false); }
  };

  const create = (e) => {
    e.preventDefault();
    guard(async () => {
      await studioApi.createKB({
        name: form.name, description: form.description || undefined,
        tags: form.tags.split(',').map((t) => t.trim()).filter(Boolean),
        embedding_model_config_id: form.embedding_model_config_id || undefined,
        chunking_config: { strategy: form.strategy, chunk_size: Number(form.chunk_size), overlap: Number(form.overlap) },
        crop_tags: form.cropTags.split(',').map((t) => t.trim()).filter(Boolean),
        region: form.region || undefined,
        season: form.season || undefined,
        source_authority: form.authority || undefined,
        trust_level: form.trustLevel,
      });
      setForm({ name: '', description: '', embedding_model_config_id: '', strategy: 'recursive', chunk_size: 600, overlap: 150, tags: '', cropTags: '', region: '', season: '', authority: '', trustLevel: 'community' });
    });
  };

  return (
    <div>
      <PageHeader title="Knowledge Bases" subtitle="Independent document collections, each with its own embedding model and chunking strategy. Documents are processed asynchronously — job status below is the real backend state." />
      <ErrorBox error={formError || error} />
      <div className="grid gap-4 xl:grid-cols-[380px_1fr]">
        <Card>
          <h2 className="mb-3 font-semibold">Create knowledge base</h2>
          <form onSubmit={create} className="space-y-3">
            <Field label="Name"><input required className={inputCls} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Rice advisory docs" /></Field>
            <Field label="Description"><textarea rows={2} className={inputCls} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
            <Field label="Embedding model" hint="Required for dense/embedding retrieval. Without one, BM25/keyword retrieval still works.">
              <select className={inputCls} value={form.embedding_model_config_id} onChange={(e) => setForm({ ...form, embedding_model_config_id: e.target.value })}>
                <option value="">— none (BM25/keyword only) —</option>
                {(data?.embeddingModels || []).map((m) => <option key={m.id} value={m.id}>{m.display_name} ({m.model_id}{m.embedding_dim ? `, dim ${m.embedding_dim}` : ''})</option>)}
              </select>
            </Field>
            <div className="grid grid-cols-3 gap-2">
              <Field label="Chunking">
                <select className={inputCls} value={form.strategy} onChange={(e) => setForm({ ...form, strategy: e.target.value })}>
                  <option value="recursive">recursive</option><option value="fixed">fixed</option><option value="paragraph">paragraph</option><option value="sentence">sentence</option>
                </select>
              </Field>
              <Field label="Chunk size"><input type="number" min="50" className={inputCls} value={form.chunk_size} onChange={(e) => setForm({ ...form, chunk_size: e.target.value })} /></Field>
              <Field label="Overlap"><input type="number" min="0" className={inputCls} value={form.overlap} onChange={(e) => setForm({ ...form, overlap: e.target.value })} /></Field>
            </div>
            <Field label="Tags (comma separated)"><input className={inputCls} value={form.tags} onChange={(e) => setForm({ ...form, tags: e.target.value })} placeholder="rice, বীজ" /></Field>
            <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-700">
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Agricultural provenance</p>
              <div className="grid grid-cols-2 gap-2">
                <Field label="Crops"><input className={inputCls} value={form.cropTags} onChange={(e) => setForm({ ...form, cropTags: e.target.value })} placeholder="rice, potato" /></Field>
                <Field label="Region"><input className={inputCls} value={form.region} onChange={(e) => setForm({ ...form, region: e.target.value })} placeholder="Rangpur" /></Field>
                <Field label="Season"><input className={inputCls} value={form.season} onChange={(e) => setForm({ ...form, season: e.target.value })} placeholder="Aman / Rabi" /></Field>
                <Field label="Authority"><input className={inputCls} value={form.authority} onChange={(e) => setForm({ ...form, authority: e.target.value })} placeholder="DAE, BARI, expert" /></Field>
              </div>
              <Field label="Trust level" hint="Shown next to citations in the farmer app. Never upgraded automatically.">
                <select className={inputCls} value={form.trustLevel} onChange={(e) => setForm({ ...form, trustLevel: e.target.value })}>
                  <option value="community">community</option>
                  <option value="expert">expert</option>
                  <option value="verified">verified</option>
                  <option value="official">official</option>
                </select>
              </Field>
            </div>
            <button className={btnCls} disabled={busy}>Create</button>
          </form>
        </Card>
        <div className="space-y-3">
          {(data?.kbs || []).length === 0 && !error && <EmptyState title="No knowledge bases yet" hint="Create one, then upload documents from its detail page." />}
          {(data?.kbs || []).map((kb) => (
            <Card key={kb.id}>
              <div className="flex flex-wrap items-center gap-2">
                <Link className="font-semibold text-emerald-700 hover:underline dark:text-emerald-300" to={`/studio/knowledge/${kb.id}`}>{kb.name}</Link>
                {kb.is_archived && <span className="rounded-full bg-slate-200 px-2 py-0.5 text-xs dark:bg-slate-700">archived</span>}
                <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${kb.trust_level === 'official' ? 'bg-emerald-100 text-emerald-800' : kb.trust_level === 'verified' || kb.trust_level === 'expert' ? 'bg-sky-100 text-sky-800' : 'bg-slate-100 text-slate-600'}`}>{kb.trust_level || 'community'}</span>
                {kb.region && <span className="rounded-full bg-amber-50 px-2 py-0.5 text-xs text-amber-800">{kb.region}{kb.season ? ` · ${kb.season}` : ''}</span>}
                <span className="ml-auto flex gap-2">
                  <button type="button" className={btnGhostCls} onClick={() => guard(() => studioApi.updateKB(kb.id, { is_archived: !kb.is_archived }))}>{kb.is_archived ? 'Restore' : 'Archive'}</button>
                  <button type="button" className={btnDangerCls} onClick={() => { if (window.confirm(`Delete knowledge base "${kb.name}" and all its documents/chunks?`)) guard(() => studioApi.deleteKB(kb.id)); }}>Delete</button>
                </span>
              </div>
              {kb.description && <p className="mt-1 text-sm text-slate-500">{kb.description}</p>}
              <p className="mt-2 text-xs text-slate-500">
                Documents: {kb.stats?.documents ?? 0} (ready {kb.stats?.ready_documents ?? 0}) · Chunks: {kb.stats?.chunks ?? 0} · Failed jobs: {kb.stats?.failed_jobs ?? 0}
                {' · '}Embedding: {kb.embedding_model_id || 'none'} {kb.embedding_dim ? `(dim ${kb.embedding_dim})` : ''}
                {' · '}Chunking: {kb.chunking_config?.strategy || 'recursive'} / {kb.chunking_config?.chunk_size || 1000}
              </p>
            </Card>
          ))}
        </div>
      </div>
    </div>
  );
}
