import { Link } from 'react-router-dom';
import { studioApi } from '../../services/studioApi';
import { btnGhostCls, Card, EmptyState, ErrorBox, PageHeader, StatusBadge, useStudioData } from './ui';

export default function DocumentsJobsPage() {
  const { data, error, reload } = useStudioData(async () => {
    const [kbs, jobs] = await Promise.all([studioApi.listKBs(), studioApi.listJobs(null)]);
    return { kbs: kbs.knowledge_bases || [], jobs: jobs.jobs || [] };
  });
  const kbName = (id) => (data?.kbs || []).find((k) => k.id === id)?.name || id?.slice(0, 8) || '—';
  return (
    <div>
      <PageHeader title="Documents & Ingestion Jobs" subtitle="Background processing across all knowledge bases. Open a knowledge base to upload documents; retry failed jobs here." actions={<button type="button" className={btnGhostCls} onClick={reload}>Refresh</button>} />
      <ErrorBox error={error} />
      <div className="mb-4 flex flex-wrap gap-2">
        {(data?.kbs || []).map((kb) => (
          <Link key={kb.id} className="rounded-full bg-white px-3 py-1.5 text-sm font-medium shadow-sm ring-1 ring-slate-200 hover:ring-emerald-400 dark:bg-slate-900 dark:ring-slate-700" to={`/studio/knowledge/${kb.id}`}>
            {kb.name} · {kb.stats?.documents ?? 0} docs
          </Link>
        ))}
      </div>
      <Card>
        {(data?.jobs || []).length === 0 && <EmptyState title="No ingestion jobs yet" hint="Upload a document in any knowledge base to start the pipeline." />}
        {(data?.jobs || []).map((j) => (
          <div key={j.id} className="border-b border-slate-100 py-2 text-sm last:border-0 dark:border-slate-800">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={j.status} />
              <span className="font-medium">{j.job_type}</span>
              <span className="text-slate-500">{kbName(j.knowledge_base_id)} · {j.stage || ''} · {j.progress}%</span>
              {j.status === 'failed' && <button type="button" className={`${btnGhostCls} ml-auto`} onClick={async () => { await studioApi.retryJob(j.id); reload(); }}>Retry</button>}
            </div>
            {j.error && <p className="mt-1 text-xs text-red-600 dark:text-red-300">{j.error}</p>}
            <p className="text-xs text-slate-400">{j.created_at ? new Date(j.created_at).toLocaleString() : ''}</p>
          </div>
        ))}
      </Card>
    </div>
  );
}
