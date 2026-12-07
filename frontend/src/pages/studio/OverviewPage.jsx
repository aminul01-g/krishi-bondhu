import { Link } from 'react-router-dom';
import { studioApi } from '../../services/studioApi';
import { Card, EmptyState, ErrorBox, PageHeader, StatusBadge, useStudioData } from './ui';

export default function OverviewPage() {
  const { data, error, loading } = useStudioData(() => studioApi.analytics());
  if (loading) return <p className="text-sm text-slate-500">Loading workspace overview…</p>;
  const counts = data?.counts || {};
  const stat = (label, value, to) => (
    <Card key={label}>
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-1 text-2xl font-bold">{value ?? 0}</p>
      {to && <Link className="mt-1 inline-block text-sm font-medium text-emerald-600 hover:underline" to={to}>Open →</Link>}
    </Card>
  );
  return (
    <div>
      <PageHeader title="Workspace Overview" subtitle="Live counts from the backend. Token totals only include traces whose provider actually reported usage." actions={<button type="button" className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-500" onClick={() => window.location.reload()}>Refresh</button>} />
      <ErrorBox error={error} />
      {data && (
        <Card className="mb-4">
          <h2 className="mb-2 font-semibold">Get started</h2>
          <ul className="space-y-1.5 text-sm">
            {[
              { label: 'Connect an AI provider', done: counts.providers > 0, to: '/studio/providers' },
              { label: 'Add a chat model and an embedding model', done: counts.models >= 2, to: '/studio/models' },
              { label: 'Create a knowledge base', done: counts.knowledge_bases > 0, to: '/studio/knowledge' },
              { label: 'Index a document (upload, text, or URL)', done: counts.chunks > 0, to: '/studio/knowledge' },
              { label: 'Run your first traced chat', done: counts.traces > 0, to: '/studio/playground' },
            ].map((step) => (
              <li key={step.label} className="flex items-center gap-2">
                <span aria-hidden="true" className={step.done ? 'text-emerald-600 font-bold' : 'text-slate-400'}>{step.done ? '✓' : '○'}</span>
                {step.done ? (
                  <span className="text-slate-600 line-through dark:text-slate-400">{step.label}</span>
                ) : (
                  <Link className="font-medium text-emerald-700 hover:underline dark:text-emerald-300" to={step.to}>{step.label}</Link>
                )}
              </li>
            ))}
          </ul>
          {(counts.providers || 0) > 0 && (counts.models || 0) >= 2 && (counts.chunks || 0) > 0 && (
            <p className="mt-2 text-xs text-slate-500">Workspace is set up — try the Retrieval Explorer or Evaluation next.</p>
          )}
        </Card>
      )}
      {!data && !error && <EmptyState title="No data yet" hint="Connect a provider, create a knowledge base, and run your first RAG chat." />}
      {data && (
        <>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            {stat('Providers', counts.providers, '/studio/providers')}
            {stat('Models', counts.models, '/studio/models')}
            {stat('Knowledge bases', counts.knowledge_bases, '/studio/knowledge')}
            {stat('Documents', counts.documents, '/studio/knowledge')}
            {stat('Chunks indexed', counts.chunks)}
            {stat('Traces', counts.traces, '/studio/traces')}
            {stat('Failed jobs', counts.failed_jobs, '/studio/knowledge-documents')}
            {stat('Pending jobs', counts.pending_jobs, '/studio/knowledge-documents')}
          </div>
          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            <Card>
              <h2 className="mb-2 font-semibold">Reported token usage</h2>
              <p className="text-sm text-slate-600 dark:text-slate-300">
                Prompt: {data.token_usage_reported?.prompt_tokens ?? 0} · Completion: {data.token_usage_reported?.completion_tokens ?? 0}
              </p>
              <p className="mt-1 text-xs text-slate-500">{data.notes}</p>
              <h3 className="mb-1 mt-4 text-sm font-semibold">Traces by operation</h3>
              {Object.keys(data.traces_by_operation || {}).length === 0 && <p className="text-sm text-slate-500">No traces yet.</p>}
              <ul className="text-sm">
                {Object.entries(data.traces_by_operation || {}).map(([op, c]) => <li key={op} className="flex justify-between py-0.5"><span>{op}</span><span>{c}</span></li>)}
              </ul>
            </Card>
            <Card>
              <h2 className="mb-2 font-semibold">Recent failed traces</h2>
              {(data.recent_failed_traces || []).length === 0 && <p className="text-sm text-slate-500">No failures recorded.</p>}
              {(data.recent_failed_traces || []).map((t) => (
                <div key={t.id} className="border-b border-slate-100 py-2 text-sm last:border-0 dark:border-slate-800">
                  <div className="flex items-center gap-2"><StatusBadge status={t.status} /><span className="font-medium">{t.operation}</span><span className="text-slate-400">{t.model_id || ''}</span></div>
                  <p className="mt-1 line-clamp-2 text-slate-500">{t.error}</p>
                </div>
              ))}
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
