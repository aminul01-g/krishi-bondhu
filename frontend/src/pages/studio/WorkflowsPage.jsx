import { useState } from 'react';
import { studioApi } from '../../services/studioApi';
import { btnCls, btnDangerCls, btnGhostCls, Card, EmptyState, ErrorBox, Field, inputCls, PageHeader, StatusBadge, useStudioData } from './ui';

let nodeCounter = 0;
const newNode = (type = 'kb_retrieve') => ({ id: `n${++nodeCounter}`, type, configText: '{}' });

export default function WorkflowsPage() {
  const { data, error, reload } = useStudioData(async () => {
    const [workflows, types] = await Promise.all([studioApi.listWorkflows(), studioApi.nodeTypes()]);
    return { workflows: workflows.workflows || [], nodeTypes: types.node_types || [] };
  });
  const [formError, setFormError] = useState('');
  const [busy, setBusy] = useState(false);
  const [name, setName] = useState('');
  const [nodes, setNodes] = useState([newNode('ingest_from_text'), newNode('kb_retrieve'), newNode('llm_generate'), newNode('output')]);
  const [executions, setExecutions] = useState({});
  const [inputsText, setInputsText] = useState('{"query": "stem borer management", "text": "Stem borer causes dead hearts. Use pheromone traps."}');

  const guard = async (fn) => {
    setBusy(true); setFormError('');
    try { await fn(); await reload(); } catch (err) { setFormError(err.message); } finally { setBusy(false); }
  };

  const buildGraph = () => {
    const parsed = nodes.map((n) => {
      let config = {};
      if (n.configText?.trim()) {
        try { config = JSON.parse(n.configText); }
        catch { throw new Error(`Node ${n.id} config must be valid JSON`); }
      }
      return { id: n.id, type: n.type, config };
    });
    const edges = parsed.slice(1).map((n, i) => ({ source: parsed[i].id, target: n.id }));
    return { nodes: parsed, edges };
  };

  const save = (e) => {
    e.preventDefault();
    guard(async () => {
      await studioApi.createWorkflow({ name, graph: buildGraph() });
      setName('');
    });
  };

  const execute = (workflow) => guard(async () => {
    let inputs = {};
    if (inputsText.trim()) {
      try { inputs = JSON.parse(inputsText); } catch { throw new Error('Execution inputs must be valid JSON'); }
    }
    const res = await studioApi.executeWorkflow(workflow.id, inputs);
    setExecutions((prev) => ({ ...prev, [workflow.id]: [...(prev[workflow.id] || []), res.execution] }));
  });

  const loadExecutions = async (workflowId) => {
    try {
      const res = await studioApi.listExecutions(workflowId);
      setExecutions((prev) => ({ ...prev, [workflowId]: res.executions || [] }));
    } catch (err) { setFormError(err.message); }
  };

  return (
    <div>
      <PageHeader title="Workflows" subtitle="Sequential node pipelines executed by the real backend services — ingest text, retrieve, generate, summarize. Only node types with working executors can be saved; invalid graphs are rejected by the API." />
      <ErrorBox error={formError || error} />
      <div className="grid gap-4 xl:grid-cols-[440px_1fr]">
        <Card>
          <h2 className="mb-3 font-semibold">Build workflow (sequential)</h2>
          <form onSubmit={save} className="space-y-3">
            <Field label="Name"><input required className={inputCls} value={name} onChange={(e) => setName(e.target.value)} /></Field>
            <div className="space-y-2">
              {nodes.map((n, idx) => (
                <div key={n.id} className="rounded-lg border border-slate-200 p-2 dark:border-slate-700">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-bold text-slate-400">{idx + 1}</span>
                    <select className={inputCls} value={n.type} onChange={(e) => setNodes(nodes.map((x) => x.id === n.id ? { ...x, type: e.target.value } : x))}>
                      {(data?.nodeTypes || []).map((t) => <option key={t} value={t}>{t}</option>)}
                    </select>
                    <button type="button" className={btnDangerCls} onClick={() => setNodes(nodes.filter((x) => x.id !== n.id))}>×</button>
                  </div>
                  <textarea rows={2} className={`${inputCls} mt-2 font-mono text-xs`} value={n.configText} onChange={(e) => setNodes(nodes.map((x) => x.id === n.id ? { ...x, configText: e.target.value } : x))} aria-label={`Config JSON for node ${n.id}`} />
                  <p className="mt-1 text-[11px] text-slate-400">ingest: {`{"knowledge_base_id": "..."} `} retrieve: {`{"knowledge_base_ids": ["..."]} `} llm: {`{"model_config_id": "..."}`}</p>
                </div>
              ))}
            </div>
            <button type="button" className={btnGhostCls} onClick={() => setNodes([...nodes, newNode()])}>+ Add node</button>
            <div><button className={btnCls} disabled={busy}>Save workflow</button></div>
          </form>
          <div className="mt-4">
            <Field label="Execution inputs (JSON)" hint="Used by the next Execute click on any workflow below.">
              <textarea rows={3} className={`${inputCls} font-mono text-xs`} value={inputsText} onChange={(e) => setInputsText(e.target.value)} />
            </Field>
          </div>
        </Card>
        <div className="space-y-3">
          {(data?.workflows || []).length === 0 && <EmptyState title="No workflows yet" hint="Build one on the left. Nodes run top-to-bottom as a validated pipeline." />}
          {(data?.workflows || []).map((w) => (
            <Card key={w.id}>
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-semibold">{w.name}</span>
                <span className="text-xs text-slate-500">{(w.graph?.nodes || []).length} nodes: {(w.graph?.nodes || []).map((n) => n.type).join(' → ')}</span>
                <span className="ml-auto flex gap-2">
                  <button type="button" className={btnGhostCls} disabled={busy} onClick={() => execute(w)}>Execute</button>
                  <button type="button" className={btnGhostCls} onClick={() => loadExecutions(w.id)}>History</button>
                  <button type="button" className={btnDangerCls} onClick={() => { if (window.confirm('Delete this workflow?')) guard(() => studioApi.deleteWorkflow(w.id)); }}>Delete</button>
                </span>
              </div>
              {(executions[w.id] || []).map((ex) => (
                <div key={ex.id} className="mt-2 border-t border-slate-100 pt-2 text-sm dark:border-slate-800">
                  <StatusBadge status={ex.status} /> <span className="text-xs text-slate-500">{ex.created_at ? new Date(ex.created_at).toLocaleString() : ''}</span>
                  {ex.error && <p className="text-red-600 dark:text-red-300">{ex.error}</p>}
                  {ex.node_results && Object.entries(ex.node_results).map(([nodeId, r]) => (
                    <p key={nodeId} className="text-xs text-slate-500">{nodeId} ({r.type}): {r.status}{r.error ? ` — ${r.error}` : ` · ${r.duration_ms}ms`}</p>
                  ))}
                </div>
              ))}
            </Card>
          ))}
        </div>
      </div>
    </div>
  );
}
