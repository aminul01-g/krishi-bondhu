import { useState } from 'react';
import { studioApi } from '../../services/studioApi';
import { btnCls, btnDangerCls, Card, EmptyState, ErrorBox, Field, inputCls, PageHeader, useStudioData } from './ui';

export default function RagStudioPage() {
  const { data, error, reload } = useStudioData(async () => {
    const [cfgs, kbs, chatModels, embModels] = await Promise.all([
      studioApi.listRagConfigs(), studioApi.listKBs(), studioApi.listModels('chat'), studioApi.listModels('embedding'),
    ]);
    return { configs: cfgs.rag_configurations || [], kbs: kbs.knowledge_bases || [], chatModels: chatModels.models || [], embModels: embModels.models || [] };
  });
  const [formError, setFormError] = useState('');
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({ name: '', kbIds: [], chat_model_config_id: '', embedding_model_config_id: '', method: 'hybrid', top_k: 5, threshold: '', system_prompt: 'Answer using the retrieved sources and cite them as [n].', query_rewriting: false });

  const toggleKb = (id) => setForm((f) => ({ ...f, kbIds: f.kbIds.includes(id) ? f.kbIds.filter((x) => x !== id) : [...f.kbIds, id] }));

  const create = (e) => {
    e.preventDefault();
    setBusy(true); setFormError('');
    studioApi.createRagConfig({
      name: form.name, knowledge_base_ids: form.kbIds,
      chat_model_config_id: form.chat_model_config_id || undefined,
      embedding_model_config_id: form.embedding_model_config_id || undefined,
      retrieval_method: form.method, top_k: Number(form.top_k),
      similarity_threshold: form.threshold === '' ? undefined : Number(form.threshold),
      system_prompt: form.system_prompt, query_rewriting: form.query_rewriting,
    }).then(reload).catch((err) => setFormError(err.message)).finally(() => setBusy(false));
  };

  return (
    <div>
      <PageHeader title="RAG Studio" subtitle="Saved retrieval+generation configurations. Sensible defaults (hybrid, top-K 5) work for nontechnical users; every knob is measured in the Retrieval Explorer and traces." />
      <ErrorBox error={formError || error} />
      <div className="grid gap-4 xl:grid-cols-[400px_1fr]">
        <Card>
          <h2 className="mb-3 font-semibold">New configuration</h2>
          <form onSubmit={create} className="space-y-3">
            <Field label="Name"><input required className={inputCls} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
            <Field label="Knowledge bases">
              <div className="space-y-1">
                {(data?.kbs || []).map((kb) => (
                  <label key={kb.id} className="flex items-center gap-2 text-sm"><input type="checkbox" checked={form.kbIds.includes(kb.id)} onChange={() => toggleKb(kb.id)} />{kb.name}</label>
                ))}
                {(data?.kbs || []).length === 0 && <span className="text-xs text-slate-500">No knowledge bases yet.</span>}
              </div>
            </Field>
            <Field label="Chat model">
              <select className={inputCls} value={form.chat_model_config_id} onChange={(e) => setForm({ ...form, chat_model_config_id: e.target.value })}>
                <option value="">Workspace default chat model</option>
                {(data?.chatModels || []).map((m) => <option key={m.id} value={m.id}>{m.display_name}</option>)}
              </select>
            </Field>
            <Field label="Embedding model">
              <select className={inputCls} value={form.embedding_model_config_id} onChange={(e) => setForm({ ...form, embedding_model_config_id: e.target.value })}>
                <option value="">Knowledge-base default</option>
                {(data?.embModels || []).map((m) => <option key={m.id} value={m.id}>{m.display_name}</option>)}
              </select>
            </Field>
            <div className="grid grid-cols-3 gap-2">
              <Field label="Method">
                <select className={inputCls} value={form.method} onChange={(e) => setForm({ ...form, method: e.target.value })}>
                  <option value="hybrid">hybrid</option><option value="dense">dense</option><option value="bm25">bm25</option><option value="keyword">keyword</option>
                </select>
              </Field>
              <Field label="Top-K"><input type="number" min="1" max="50" className={inputCls} value={form.top_k} onChange={(e) => setForm({ ...form, top_k: e.target.value })} /></Field>
              <Field label="Threshold"><input type="number" step="0.01" min="0" max="1" className={inputCls} value={form.threshold} onChange={(e) => setForm({ ...form, threshold: e.target.value })} placeholder="optional" /></Field>
            </div>
            <Field label="System prompt"><textarea rows={3} className={inputCls} value={form.system_prompt} onChange={(e) => setForm({ ...form, system_prompt: e.target.value })} /></Field>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={form.query_rewriting} onChange={(e) => setForm({ ...form, query_rewriting: e.target.checked })} /> Query rewriting (extra LLM call)</label>
            <button className={btnCls} disabled={busy}>Save configuration</button>
          </form>
        </Card>
        <div className="space-y-3">
          {(data?.configs || []).length === 0 && <EmptyState title="No RAG configurations" hint="Use the Retrieval Explorer and Playground with workspace defaults, or save a named configuration here." />}
          {(data?.configs || []).map((c) => (
            <Card key={c.id}>
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-semibold">{c.name}</span>
                <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs dark:bg-slate-800">{c.retrieval_method} · top-{c.top_k}</span>
                <button type="button" className={`${btnDangerCls} ml-auto`} onClick={async () => { if (window.confirm('Delete this configuration?')) { await studioApi.deleteRagConfig(c.id); reload(); } }}>Delete</button>
              </div>
              <p className="mt-1 text-xs text-slate-500">KBs: {(c.knowledge_base_ids || []).length} · rewriting: {String(c.query_rewriting)}</p>
              {c.system_prompt && <p className="mt-1 line-clamp-2 text-sm text-slate-500">{c.system_prompt}</p>}
            </Card>
          ))}
        </div>
      </div>
    </div>
  );
}
