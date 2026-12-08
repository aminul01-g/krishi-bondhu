import { useState } from 'react';
import { Link } from 'react-router-dom';
import { studioApi } from '../../services/studioApi';
import { btnCls, btnDangerCls, btnGhostCls, Card, EmptyState, ErrorBox, Field, inputCls, PageHeader, useStudioData } from './ui';

export default function AgentsPage() {
  const { data, error, reload } = useStudioData(async () => {
    const [agents, kbs, models, templates] = await Promise.all([
      studioApi.listAgents(), studioApi.listKBs(), studioApi.listModels('chat'), studioApi.listAgentTemplates(),
    ]);
    return { agents: agents.agents || [], allowedTools: agents.allowed_tools || [], kbs: kbs.knowledge_bases || [], models: models.models || [], templates: templates.templates || [] };
  });
  const [formError, setFormError] = useState('');
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({ name: '', description: '', system_prompt: '', model_config_id: '', kbIds: [], tool_names: ['kb_search'], language: 'en' });

  const guard = async (fn) => {
    setBusy(true); setFormError('');
    try { await fn(); await reload(); } catch (err) { setFormError(err.message); } finally { setBusy(false); }
  };
  const toggle = (key, value) => setForm((f) => ({ ...f, [key]: f[key].includes(value) ? f[key].filter((x) => x !== value) : [...f[key], value] }));

  const create = (e) => {
    e.preventDefault();
    guard(async () => {
      await studioApi.createAgent({
        name: form.name, description: form.description || undefined, system_prompt: form.system_prompt || undefined,
        model_config_id: form.model_config_id || undefined, knowledge_base_ids: form.kbIds,
        tool_names: form.tool_names, language: form.language,
      });
      setForm({ name: '', description: '', system_prompt: '', model_config_id: '', kbIds: [], tool_names: ['kb_search'], language: 'en' });
    });
  };

  return (
    <div>
      <PageHeader title="AI Agents" subtitle="Specialized assistants bound to a model, knowledge bases and an allowlist of real tools (kb_search plus the intelligence-layer domain tools). Weather/market tools report honestly when GPS or data is unavailable." actions={<button type="button" className={btnGhostCls} disabled={busy} onClick={() => guard(() => studioApi.seedAgentTemplates())}>Seed agriculture templates</button>} />
      <ErrorBox error={formError || error} />
      <div className="grid gap-4 xl:grid-cols-[400px_1fr]">
        <div className="space-y-4">
          <Card>
            <h2 className="mb-3 font-semibold">New agent</h2>
            <form onSubmit={create} className="space-y-3">
              <Field label="Name"><input required className={inputCls} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
              <Field label="Description"><textarea rows={2} className={inputCls} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
              <Field label="System instructions"><textarea rows={4} className={inputCls} value={form.system_prompt} onChange={(e) => setForm({ ...form, system_prompt: e.target.value })} placeholder="You are a careful agronomy advisor…" /></Field>
              <Field label="Chat/vision model">
                <select className={inputCls} value={form.model_config_id} onChange={(e) => setForm({ ...form, model_config_id: e.target.value })}>
                  <option value="">Workspace default chat model</option>
                  {(data?.models || []).map((m) => <option key={m.id} value={m.id}>{m.display_name}</option>)}
                </select>
              </Field>
              <Field label="Language">
                <select className={inputCls} value={form.language} onChange={(e) => setForm({ ...form, language: e.target.value })}>
                  <option value="en">English</option><option value="bn">Bengali</option>
                </select>
              </Field>
              <Field label="Knowledge bases">
                {(data?.kbs || []).map((kb) => (
                  <label key={kb.id} className="flex items-center gap-2 text-sm"><input type="checkbox" checked={form.kbIds.includes(kb.id)} onChange={() => toggle('kbIds', kb.id)} />{kb.name}</label>
                ))}
              </Field>
              <Field label="Tools" hint="Only implemented tools can be bound.">
                {(data?.allowedTools || []).map((t) => (
                  <label key={t} className="flex items-center gap-2 text-sm"><input type="checkbox" checked={form.tool_names.includes(t)} onChange={() => toggle('tool_names', t)} />{t}</label>
                ))}
              </Field>
              <button className={btnCls} disabled={busy}>Create agent</button>
            </form>
          </Card>
          <Card>
            <h2 className="mb-2 font-semibold">Agriculture templates</h2>
            <ul className="space-y-1 text-sm text-slate-600 dark:text-slate-300">
              {(data?.templates || []).map((t) => <li key={t.name}><span className="font-medium text-slate-800 dark:text-slate-100">{t.name}</span> — {t.description}</li>)}
            </ul>
          </Card>
        </div>
        <div className="space-y-3">
          {(data?.agents || []).length === 0 && <EmptyState title="No agents yet" hint="Create one, or seed the agriculture templates." />}
          {(data?.agents || []).map((a) => (
            <Card key={a.id}>
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-semibold">{a.name}</span>
                <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs dark:bg-slate-800">{a.language}</span>
                <span className="text-xs text-slate-500">tools: {(a.tool_names || []).join(', ') || 'none'} · KBs: {(a.knowledge_base_ids || []).length}</span>
                <span className="ml-auto flex gap-2">
                  <Link className={btnGhostCls} to="/studio/playground">Chat</Link>
                  <button type="button" className={btnDangerCls} onClick={() => { if (window.confirm('Delete this agent?')) guard(() => studioApi.deleteAgent(a.id)); }}>Delete</button>
                </span>
              </div>
              {a.description && <p className="mt-1 text-sm text-slate-500">{a.description}</p>}
            </Card>
          ))}
        </div>
      </div>
    </div>
  );
}
