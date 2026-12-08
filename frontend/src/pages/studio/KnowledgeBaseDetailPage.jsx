import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { studioApi } from '../../services/studioApi';
import { btnCls, btnDangerCls, btnGhostCls, Card, EmptyState, ErrorBox, Field, inputCls, PageHeader, StatusBadge, useStudioData } from './ui';

export default function KnowledgeBaseDetailPage() {
  const { kbId } = useParams();
  const { data, error, reload } = useStudioData(async () => {
    const [kb, docs, jobs] = await Promise.all([
      studioApi.getKB(kbId), studioApi.listDocuments(kbId), studioApi.listJobs(kbId),
    ]);
    return { kb, documents: docs.documents || [], jobs: jobs.jobs || [] };
  });
  // Auto-poll while ingestion is active so job completion appears without
  // manual refresh (previously users saw stale "0 chunks" indefinitely).
  useEffect(() => {
    const active = [...(data?.documents || []), ...(data?.jobs || [])]
      .some((x) => ['pending', 'processing', 'running'].includes(x.status));
    if (!active) return undefined;
    const timer = setInterval(reload, 3000);
    return () => clearInterval(timer);
  }, [data, reload]);

  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState('');
  const [url, setUrl] = useState('');
  const [textTitle, setTextTitle] = useState('');
  const [textBody, setTextBody] = useState('');

  const guard = async (fn) => {
    setBusy(true); setFormError('');
    try { await fn(); await reload(); }
    catch (err) { setFormError(err.message); }
    finally { setBusy(false); }
  };

  const onUpload = (e) => { const f = e.target.files?.[0]; if (f) guard(() => studioApi.uploadDocument(kbId, f)); e.target.value = ''; };
  const onReplace = (docId) => (e) => { const f = e.target.files?.[0]; if (f) guard(() => studioApi.replaceDocument(docId, f)); e.target.value = ''; };

  return (
    <div>
      <Link className="text-sm font-medium text-emerald-600 hover:underline" to="/studio/knowledge">← All knowledge bases</Link>
      <PageHeader title={data?.kb?.name || 'Knowledge base'} subtitle="Uploads run through parse → chunk → embed → index in the background. Poll with Refresh — progress is real backend state, not animation." actions={<button type="button" className={btnGhostCls} onClick={reload}>Refresh status</button>} />
      <ErrorBox error={formError || error} />
      {data?.kb && (
        <p className="mb-4 text-sm text-slate-500">
          Embedding: {data.kb.embedding_model_id || 'none'} {data.kb.embedding_dim ? `(dim ${data.kb.embedding_dim})` : ''} ·
          Chunking: {data.kb.chunking_config?.strategy || 'recursive'} / size {data.kb.chunking_config?.chunk_size || 1000} / overlap {data.kb.chunking_config?.overlap ?? 150} ·
          Documents: {data.kb.stats?.documents ?? 0} · Chunks: {data.kb.stats?.chunks ?? 0} ·
          Trust: {data.kb.trust_level || 'community'}{data.kb.source_authority ? ` (${data.kb.source_authority})` : ''} ·
          Crops: {(data.kb.crop_tags || []).join(', ') || 'none'} · Region: {data.kb.region || '—'} · Season: {data.kb.season || '—'}
        </p>
      )}
      <div className="grid gap-4 xl:grid-cols-3">
        <div className="space-y-4 xl:col-span-2">
          <Card>
            <h2 className="mb-2 font-semibold">Documents</h2>
            {(data?.documents || []).length === 0 && <EmptyState title="No documents yet" hint="Upload a file, paste text, or ingest a URL." />}
            <div className="space-y-2">
              {(data?.documents || []).map((d) => (
                <div key={d.id} className="flex flex-wrap items-center gap-2 border-b border-slate-100 py-2 last:border-0 dark:border-slate-800">
                  <div className="min-w-0">
                    <p className="truncate font-medium">{d.title}</p>
                    <p className="text-xs text-slate-500">{d.source_type} · v{d.current_version} · {d.chunk_count ?? 0} chunks{d.error ? ` · ${d.error}` : ''}</p>
                  </div>
                  <StatusBadge status={d.status} />
                  <select
                    aria-label={`Review status for ${d.title}`}
                    className={`rounded-full border px-2 py-0.5 text-xs font-semibold ${d.review_status === 'rejected' ? 'border-red-200 bg-red-50 text-red-700' : d.review_status === 'published' ? 'border-emerald-200 bg-emerald-50 text-emerald-700' : 'border-amber-200 bg-amber-50 text-amber-700'}`}
                    value={d.review_status || 'published'}
                    disabled={busy}
                    onChange={(e) => guard(() => studioApi.reviewDocument(d.id, e.target.value))}
                  >
                    <option value="draft">draft</option>
                    <option value="in_review">in review</option>
                    <option value="published">published</option>
                    <option value="rejected">rejected</option>
                  </select>
                  <span className="ml-auto flex flex-wrap gap-1">
                    <button type="button" className={btnGhostCls} onClick={() => guard(() => studioApi.reindexDocument(d.id))}>Re-index</button>
                    <label className={`${btnGhostCls} cursor-pointer`}>Replace<input type="file" className="hidden" disabled={busy} onChange={onReplace(d.id)} /></label>
                    <button type="button" className={btnDangerCls} onClick={() => { if (window.confirm('Delete document and its chunks?')) guard(() => studioApi.deleteDocument(d.id)); }}>Delete</button>
                  </span>
                </div>
              ))}
            </div>
          </Card>
          <Card>
            <h2 className="mb-2 font-semibold">Ingestion jobs</h2>
            {(data?.jobs || []).length === 0 && <p className="text-sm text-slate-500">No jobs yet.</p>}
            {(data?.jobs || []).map((j) => (
              <div key={j.id} className="border-b border-slate-100 py-2 text-sm last:border-0 dark:border-slate-800">
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge status={j.status} /><span className="font-medium">{j.job_type}</span><span className="text-slate-500">{j.stage || ''} · {j.progress}% · attempts {j.attempts}/{j.max_attempts}</span>
                  {j.status === 'failed' && <button type="button" className={`${btnGhostCls} ml-auto`} onClick={() => guard(() => studioApi.retryJob(j.id))}>Retry</button>}
                </div>
                <div className="mt-1 h-1.5 overflow-hidden rounded bg-slate-100 dark:bg-slate-800"><div className="h-full bg-emerald-500 transition-all" style={{ width: `${j.progress || 0}%` }} /></div>
                {j.error && <p className="mt-1 text-xs text-red-600 dark:text-red-300">{j.error}</p>}
                {j.result && <p className="mt-1 text-xs text-slate-500">Chunks: {j.result.chunk_count ?? '—'} · embedding dim: {j.result.embedding_dim ?? 'none'}</p>}
              </div>
            ))}
          </Card>
        </div>
        <div className="space-y-4">
          <Card>
            <h2 className="mb-2 font-semibold">Upload file</h2>
            <p className="mb-2 text-xs text-slate-500">PDF, DOCX, TXT, Markdown, CSV, XLSX, HTML, JSON (max from KB_MAX_UPLOAD_MB, default 25MB).</p>
            <label className={`${btnCls} inline-block cursor-pointer`}>
              Choose &amp; upload<input type="file" className="hidden" disabled={busy} onChange={onUpload} accept=".pdf,.docx,.txt,.md,.markdown,.csv,.xlsx,.html,.htm,.json" />
            </label>
          </Card>
          <Card>
            <h2 className="mb-2 font-semibold">Ingest from URL</h2>
            <p className="mb-2 text-xs text-slate-500">Public http(s) URLs only. Private/loopback addresses are blocked (SSRF protection).</p>
            <form onSubmit={(e) => { e.preventDefault(); guard(() => studioApi.createUrlDocument(kbId, url)); }} className="space-y-2">
              <Field label="URL"><input required type="url" className={inputCls} value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://example.org/advisory.html" /></Field>
              <button className={btnCls} disabled={busy}>Ingest URL</button>
            </form>
          </Card>
          <Card>
            <h2 className="mb-2 font-semibold">Add text document</h2>
            <form onSubmit={(e) => { e.preventDefault(); guard(async () => { await studioApi.createTextDocument(kbId, textTitle, textBody); setTextTitle(''); setTextBody(''); }); }} className="space-y-2">
              <Field label="Title"><input required className={inputCls} value={textTitle} onChange={(e) => setTextTitle(e.target.value)} /></Field>
              <Field label="Text"><textarea required rows={6} className={inputCls} value={textBody} onChange={(e) => setTextBody(e.target.value)} /></Field>
              <button className={btnCls} disabled={busy}>Add &amp; index</button>
            </form>
          </Card>
        </div>
      </div>
    </div>
  );
}
