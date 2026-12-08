import { useEffect, useState } from 'react';
import { studioApi } from '../../services/studioApi';
import { btnCls, Card, EmptyState, ErrorBox, PageHeader } from './ui';

/**
 * Knowledge Intelligence: deterministic scan of one knowledge base for
 * cross-document numeric contradictions (review candidates with the exact
 * supporting claims) and crop/topic coverage gaps. Nothing here asserts
 * which recommendation is correct — a curator reviews and decides.
 */
export default function KnowledgeIntelligencePage() {
  const [kbs, setKbs] = useState([]);
  const [kbId, setKbId] = useState('');
  const [report, setReport] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    studioApi.listKBs()
      .then((data) => {
        const list = data?.knowledge_bases || data?.knowledgeBases || (Array.isArray(data) ? data : []);
        setKbs(list);
        if (list[0]) setKbId(list[0].id);
      })
      .catch((err) => setError(err.message));
  }, []);

  const scan = async () => {
    if (!kbId) return;
    setBusy(true);
    setError('');
    try {
      setReport(await studioApi.kbIntelligence(kbId));
    } catch (err) {
      setReport(null);
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const contradictions = report?.contradictions || [];
  const coverage = report?.coverage?.coverage || [];

  return (
    <div>
      <PageHeader
        title="Knowledge Intelligence"
        subtitle="Scan a knowledge base for disagreeing numeric recommendations across documents and for crop topics with no supporting evidence. Contradictions are review candidates with provenance — never automatic verdicts."
      />
      <ErrorBox error={error} />
      <Card className="mb-4">
        <div className="flex flex-wrap items-end gap-3">
          <label className="block min-w-64 flex-1">
            <span className="mb-1 block text-micro font-semibold uppercase tracking-wide text-text-tertiary">Knowledge base</span>
            <select
              className="w-full rounded-input border border-border bg-surface px-3 py-2 text-body"
              value={kbId}
              onChange={(e) => { setKbId(e.target.value); setReport(null); }}
            >
              {kbs.length === 0 && <option value="">No knowledge bases yet</option>}
              {kbs.map((kb) => <option key={kb.id} value={kb.id}>{kb.name}</option>)}
            </select>
          </label>
          <button type="button" className={btnCls} disabled={!kbId || busy} onClick={scan}>
            {busy ? 'Scanning…' : 'Scan knowledge base'}
          </button>
        </div>
        {report && (
          <p className="mt-3 text-caption text-text-secondary">
            {report.summary?.chunk_count ?? 0} chunks scanned ·{' '}
            {report.summary?.contradiction_candidates ?? 0} contradiction candidate(s) ·{' '}
            {report.summary?.missing_topic_cells ?? 0} missing topic cell(s) · crops:{' '}
            {(report.summary?.scoped_crops || []).join(', ') || 'none detected'}
          </p>
        )}
      </Card>

      {report && contradictions.length === 0 && (
        <EmptyState title="No contradiction candidates" hint="No crop/topic recommendation diverges across documents by 1.5x or more in this knowledge base." />
      )}
      <div className="space-y-3">
        {contradictions.map((c, i) => (
          <Card key={i}>
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-warning-light px-2 py-0.5 text-xs font-bold text-warning-dark">
                {c.crop} · {c.topic} · {c.unit_family}
              </span>
              <span className="rounded-full bg-amber-50 px-2 py-0.5 text-xs text-amber-800">
                spread {c.spread_ratio}x — expert review needed
              </span>
            </div>
            <p className="mt-2 text-caption text-text-secondary">{c.note}</p>
            <ul className="mt-2 space-y-2">
              {c.claims.map((claim, j) => (
                <li key={j} className="rounded-input border border-border bg-bg px-3 py-2">
                  <span className="text-sm font-semibold text-text-primary">
                    {claim.value} <span className="font-normal text-text-secondary">({claim.raw_value}{claim.raw_unit})</span>
                  </span>{' '}
                  <span className="text-xs text-text-tertiary">— {claim.document_title || claim.document_id || 'unknown document'}</span>
                  <p className="mt-0.5 text-caption text-text-secondary">“{claim.snippet}”</p>
                </li>
              ))}
            </ul>
          </Card>
        ))}
      </div>

      {report && (
        <div className="mt-5 space-y-3">
          <h2 className="text-body-lg font-semibold text-text-primary">Coverage by crop</h2>
          {coverage.map((row) => (
            <Card key={row.crop}>
              <p className="text-sm font-semibold text-text-primary">{row.crop}</p>
              <p className="mt-1 text-caption text-text-secondary">
                Present: {row.topics_present.length ? row.topics_present.join(', ') : '—'}
              </p>
              <p className="mt-1 text-caption text-text-secondary">
                Missing: {row.topics_missing.length ? row.topics_missing.join(', ') : 'none'}
              </p>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
