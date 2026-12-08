import { Link } from 'react-router-dom';
import { studioApi } from '../../services/studioApi';
import { Badge, Stat } from '../../components/ui';
import { CheckCircle, Clock, Refresh } from '../../components/ui/Icons.jsx';
import { btnGhostCls, Card, EmptyState, ErrorBox, PageHeader, StatusBadge, useStudioData } from './ui';

const SETUP_STEPS = (counts) => [
  { label: 'Connect an AI provider', done: counts.providers > 0, to: '/studio/providers' },
  { label: 'Add a chat model and an embedding model', done: counts.models >= 2, to: '/studio/models' },
  { label: 'Create a knowledge base', done: counts.knowledge_bases > 0, to: '/studio/knowledge' },
  { label: 'Index a document (upload, text, or URL)', done: counts.chunks > 0, to: '/studio/knowledge' },
  { label: 'Run your first traced chat', done: counts.traces > 0, to: '/studio/playground' },
];

export default function OverviewPage() {
  const { data, error, loading, reload } = useStudioData(() => studioApi.analytics());
  if (loading && !data) return <p className="text-caption text-text-secondary">Loading workspace overview…</p>;
  const counts = data?.counts || {};
  const steps = SETUP_STEPS(counts);
  const isSetUp = steps.every((step) => step.done);

  const stat = (label, value, to) => (
    <Card key={label} className="flex flex-col justify-between">
      <Stat label={label} value={value ?? 0} />
      {to && (
        <Link className="mt-2 inline-flex items-center text-caption font-semibold text-primary hover:underline" to={to}>
          Open →
        </Link>
      )}
    </Card>
  );

  return (
    <div>
      <PageHeader
        title="Workspace Overview"
        subtitle="Agricultural knowledge operations: what is connected, what is indexed, and what needs attention. Counts are live backend state; token totals only include traces whose provider actually reported usage."
        actions={(
          <button type="button" className={btnGhostCls} onClick={reload}>
            <Refresh size={14} /> Refresh
          </button>
        )}
      />
      <ErrorBox error={error} />

      {data && (
        <Card className="mb-4">
          <div className="mb-2 flex items-center justify-between gap-2">
            <h2 className="font-semibold text-text-primary">Get started</h2>
            {isSetUp ? <Badge tone="success">workspace ready</Badge> : <Badge tone="warning">setup incomplete</Badge>}
          </div>
          <ul className="space-y-1.5">
            {steps.map((step) => (
              <li key={step.label} className="flex items-center gap-2 text-caption">
                {step.done ? <CheckCircle size={15} className="shrink-0 text-success" /> : <Clock size={15} className="shrink-0 text-text-tertiary" />}
                {step.done ? (
                  <span className="text-text-tertiary line-through">{step.label}</span>
                ) : (
                  <Link className="font-medium text-primary hover:underline" to={step.to}>{step.label}</Link>
                )}
              </li>
            ))}
          </ul>
          {isSetUp && (
            <p className="mt-2 text-micro text-text-tertiary">
              Workspace is set up — try the Retrieval Explorer, Evaluation, or review the Farmer Feedback queue next.
            </p>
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
              <h2 className="mb-2 font-semibold text-text-primary">Reported token usage</h2>
              <p className="text-caption text-text-secondary">
                Prompt: {data.token_usage_reported?.prompt_tokens ?? 0} · Completion: {data.token_usage_reported?.completion_tokens ?? 0}
              </p>
              <p className="mt-1 text-micro text-text-tertiary">{data.notes}</p>
              <h3 className="mb-1 mt-4 text-caption font-semibold text-text-primary">Traces by operation</h3>
              {Object.keys(data.traces_by_operation || {}).length === 0 && <p className="text-caption text-text-secondary">No traces yet.</p>}
              <ul className="text-caption text-text-secondary">
                {Object.entries(data.traces_by_operation || {}).map(([op, c]) => (
                  <li key={op} className="flex justify-between py-0.5"><span>{op}</span><span className="tabular-nums">{c}</span></li>
                ))}
              </ul>
            </Card>
            <Card>
              <h2 className="mb-2 font-semibold text-text-primary">Recent failed traces</h2>
              {(data.recent_failed_traces || []).length === 0 && <p className="text-caption text-text-secondary">No failures recorded.</p>}
              {(data.recent_failed_traces || []).map((t) => (
                <div key={t.id} className="border-b border-border py-2 text-caption last:border-0">
                  <div className="flex items-center gap-2">
                    <StatusBadge status={t.status} />
                    <span className="font-medium text-text-primary">{t.operation}</span>
                    <span className="text-text-tertiary">{t.model_id || ''}</span>
                  </div>
                  <p className="mt-1 line-clamp-2 text-text-secondary">{t.error}</p>
                </div>
              ))}
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
