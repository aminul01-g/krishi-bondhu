import { useState } from 'react';
import { studioApi } from '../../services/studioApi';
import { btnCls, btnDangerCls, btnGhostCls, Card, EmptyState, ErrorBox, Field, inputCls, PageHeader, StatusBadge, useStudioData } from './ui';

const ROLES = ['chat', 'embedding', 'rerank', 'vision', 'audio'];

export default function ProvidersPage() {
  const { data, error, reload } = useStudioData(async () => {
    const [presets, providers, models] = await Promise.all([
      studioApi.presets(), studioApi.listProviders(), studioApi.listModels(),
    ]);
    return { presets: presets.presets || [], providers: providers.providers || [], models: models.models || [] };
  });
  const [formError, setFormError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState('');
  const [providerForm, setProviderForm] = useState({ name: '', provider_type: 'openai', base_url: '', api_key: '', is_default: false });
  const [modelForm, setModelForm] = useState({ provider_connection_id: '', provider_type: 'local', model_id: '', display_name: '', role: 'chat', embedding_dim: '', is_default: false });
  const [discovered, setDiscovered] = useState(null);

  const presets = data?.presets || [];
  const providers = data?.providers || [];
  const models = data?.models || [];
  const activePreset = presets.find((p) => p.provider_type === providerForm.provider_type);

  const guard = async (label, fn) => {
    setBusy(label); setFormError('');
    try { await fn(); await reload(); }
    catch (err) { setFormError(err.message); }
    finally { setBusy(''); }
  };

  const createProvider = (e) => {
    e.preventDefault();
    guard('provider', async () => {
      await studioApi.createProvider({
        name: providerForm.name, provider_type: providerForm.provider_type,
        base_url: providerForm.base_url || activePreset?.default_base_url || null,
        api_key: providerForm.api_key || null, is_default: providerForm.is_default,
      });
      setProviderForm({ name: '', provider_type: 'openai', base_url: '', api_key: '', is_default: false });
    });
  };

  const createModel = (e) => {
    e.preventDefault();
    guard('model', async () => {
      const body = {
        model_id: modelForm.model_id, display_name: modelForm.display_name || undefined,
        role: modelForm.role, is_default: modelForm.is_default,
        embedding_dim: modelForm.embedding_dim ? Number(modelForm.embedding_dim) : undefined,
      };
      if (modelForm.provider_connection_id) body.provider_connection_id = modelForm.provider_connection_id;
      else body.provider_type = modelForm.provider_type || 'local';
      await studioApi.createModel(body);
      setModelForm({ provider_connection_id: '', provider_type: 'local', model_id: '', display_name: '', role: 'chat', embedding_dim: '', is_default: false });
    });
  };

  const discover = (id) => guard('discover', async () => {
    const res = await studioApi.discoverModels(id);
    setDiscovered({ providerId: id, models: res.models || [] });
  });

  return (
    <div>
      <PageHeader title="Providers, Credentials & Models" subtitle="Connect your own AI providers. API keys are encrypted at rest and are never shown again after saving — only a last-4 hint is kept." />
      <ErrorBox error={formError || error} />
      {notice && <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950 dark:text-emerald-200">{notice}</div>}
      <div className="grid gap-4 xl:grid-cols-2">
        <Card>
          <h2 className="mb-3 font-semibold">Connect a provider</h2>
          <form onSubmit={createProvider} className="space-y-3">
            <Field label="Display name"><input required className={inputCls} value={providerForm.name} onChange={(e) => setProviderForm({ ...providerForm, name: e.target.value })} placeholder="My OpenAI key" /></Field>
            <Field label="Provider type">
              <select className={inputCls} value={providerForm.provider_type} onChange={(e) => setProviderForm({ ...providerForm, provider_type: e.target.value, base_url: '' })}>
                {presets.map((p) => <option key={p.provider_type} value={p.provider_type}>{p.label}</option>)}
              </select>
            </Field>
            <Field label={activePreset?.requires_base_url ? 'Base URL (required)' : 'Base URL (optional override)'} hint={activePreset?.default_base_url ? `Default: ${activePreset.default_base_url}` : 'e.g. https://…/v1 for Ollama, vLLM or a custom gateway'}>
              <input className={inputCls} value={providerForm.base_url} onChange={(e) => setProviderForm({ ...providerForm, base_url: e.target.value })} placeholder={activePreset?.default_base_url || 'https://…/v1'} />
            </Field>
            <Field label={activePreset?.requires_key ? 'API key (required by provider)' : 'API key (if required)'} hint="Stored encrypted; never returned by the API.">
              <input type="password" autoComplete="new-password" className={inputCls} value={providerForm.api_key} onChange={(e) => setProviderForm({ ...providerForm, api_key: e.target.value })} />
            </Field>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={providerForm.is_default} onChange={(e) => setProviderForm({ ...providerForm, is_default: e.target.checked })} /> Default provider connection</label>
            <button className={btnCls} disabled={busy === 'provider'}>Add provider</button>
          </form>
        </Card>
        <Card>
          <h2 className="mb-3 font-semibold">Add a model</h2>
          <form onSubmit={createModel} className="space-y-3">
            <Field label="Provider connection">
              <select className={inputCls} value={modelForm.provider_connection_id} onChange={(e) => setModelForm({ ...modelForm, provider_connection_id: e.target.value })}>
                <option value="">— connection-less (local/mock by type below) —</option>
                {providers.map((p) => <option key={p.id} value={p.id}>{p.name} ({p.provider_type})</option>)}
              </select>
            </Field>
            {!modelForm.provider_connection_id && (
              <Field label="Connection-less type">
                <select className={inputCls} value={modelForm.provider_type} onChange={(e) => setModelForm({ ...modelForm, provider_type: e.target.value })}>
                  <option value="local">Local (sentence-transformers, embeddings)</option>
                  <option value="mock">Mock (deterministic, tests/demo)</option>
                </select>
              </Field>
            )}
            <div className="grid grid-cols-2 gap-2">
              <Field label="Model identifier (exact)"><input required className={inputCls} value={modelForm.model_id} onChange={(e) => setModelForm({ ...modelForm, model_id: e.target.value })} placeholder="gpt-4o-mini / models/gemini-2.5-flash" /></Field>
              <Field label="Display name"><input className={inputCls} value={modelForm.display_name} onChange={(e) => setModelForm({ ...modelForm, display_name: e.target.value })} /></Field>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <Field label="Role">
                <select className={inputCls} value={modelForm.role} onChange={(e) => setModelForm({ ...modelForm, role: e.target.value })}>
                  {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
                </select>
              </Field>
              <Field label="Embedding dim (if known)"><input type="number" className={inputCls} value={modelForm.embedding_dim} onChange={(e) => setModelForm({ ...modelForm, embedding_dim: e.target.value })} placeholder="e.g. 1536" /></Field>
            </div>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={modelForm.is_default} onChange={(e) => setModelForm({ ...modelForm, is_default: e.target.checked })} /> Default for this role</label>
            <button className={btnCls} disabled={busy === 'model'}>Add model</button>
          </form>
        </Card>
      </div>

      <div className="mt-4 space-y-4">
        {providers.length === 0 && <EmptyState title="No providers connected" hint="Add one above, or use the deterministic Mock provider (type: mock) to explore without credentials." />}
        {providers.map((p) => (
          <Card key={p.id}>
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold">{p.name}</span>
              <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs dark:bg-slate-800">{p.provider_type}</span>
              {p.is_default && <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-xs font-semibold text-emerald-800 dark:bg-emerald-900 dark:text-emerald-200">default</span>}
              {!p.is_enabled && <StatusBadge status="failed" />}
              <span className="text-xs text-slate-500">{p.has_api_key ? `key ${p.api_key_hint || 'saved'}` : 'no key saved'}</span>
              <span className="ml-auto flex flex-wrap gap-2">
                <button type="button" className={btnGhostCls} disabled={busy !== ''} onClick={async () => { setNotice(''); setFormError(''); try { const r = await studioApi.testProvider(p.id); if (r.ok) setNotice(r.detail || 'Connection OK'); else setFormError(r.detail || 'Connection failed'); } catch (err) { setFormError(err.message); } await reload(); }}>Test connection</button>
                <button type="button" className={btnGhostCls} disabled={busy !== ''} onClick={() => discover(p.id)}>Discover models</button>
                <button type="button" className={btnGhostCls} onClick={() => guard('toggle', () => studioApi.updateProvider(p.id, { is_enabled: !p.is_enabled }))}>{p.is_enabled ? 'Disable' : 'Enable'}</button>
                <button type="button" className={btnDangerCls} onClick={() => { if (window.confirm(`Delete provider ${p.name}?`)) guard('delete', () => studioApi.deleteProvider(p.id)); }}>Delete</button>
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-500">
              {p.base_url || 'default endpoint'} · last test: {p.last_test_status || 'untested'}{p.last_test_message ? ` — ${p.last_test_message}` : ''}
            </p>
            {discovered?.providerId === p.id && (
              <div className="mt-2 rounded-lg bg-slate-50 p-3 text-sm dark:bg-slate-800">
                <p className="font-medium">Discovered models ({discovered.models.length}) — click to import as chat/embedding by capability:</p>
                <div className="mt-1 flex flex-wrap gap-1">
                  {discovered.models.map((m) => (
                    <button key={m.model_id} type="button" className={btnGhostCls} onClick={() => guard('import', async () => {
                      const role = (m.capabilities || []).includes('embedding') && !(m.capabilities || []).includes('chat') ? 'embedding' : 'chat';
                      await studioApi.createModel({ provider_connection_id: p.id, model_id: m.model_id, display_name: m.display_name || m.model_id, role, capabilities: m.capabilities || [] });
                    })}>{m.model_id}</button>
                  ))}
                  {discovered.models.length === 0 && <span className="text-slate-500">None returned.</span>}
                </div>
              </div>
            )}
          </Card>
        ))}
      </div>

      <h2 className="mb-2 mt-6 font-semibold">Models</h2>
      {models.length === 0 && <EmptyState title="No models configured" hint="Add a chat model and an embedding model to run RAG." />}
      <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-700">
        <table className="w-full min-w-[720px] text-sm">
          <thead className="bg-slate-100 text-left dark:bg-slate-800"><tr>{['Model', 'Role', 'Provider', 'Capabilities', 'Dim', 'Default', ''].map((h) => <th key={h} className="px-3 py-2 font-semibold">{h}</th>)}</tr></thead>
          <tbody>
            {models.map((m) => (
              <tr key={m.id} className="border-t border-slate-100 dark:border-slate-800">
                <td className="px-3 py-2"><span className="font-medium">{m.display_name}</span><span className="block text-xs text-slate-500">{m.model_id}</span></td>
                <td className="px-3 py-2">{m.role}</td>
                <td className="px-3 py-2">{m.provider_type || providers.find((p) => p.id === m.provider_connection_id)?.provider_type || '—'}</td>
                <td className="px-3 py-2">{(m.capabilities || []).join(', ') || '—'}</td>
                <td className="px-3 py-2">{m.embedding_dim || '—'}</td>
                <td className="px-3 py-2">{m.is_default ? '★' : ''}</td>
                <td className="px-3 py-2 text-right whitespace-nowrap">
                  {!m.is_default && <button type="button" className={`${btnGhostCls} mr-1`} onClick={() => guard('defmodel', () => studioApi.updateModel(m.id, { is_default: true }))}>Make default</button>}
                  <button type="button" className={btnDangerCls} onClick={() => { if (window.confirm('Delete this model?')) guard('delmodel', () => studioApi.deleteModel(m.id)); }}>Delete</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
