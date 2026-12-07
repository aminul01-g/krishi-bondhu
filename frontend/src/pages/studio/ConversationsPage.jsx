import { Link } from 'react-router-dom';
import { studioApi } from '../../services/studioApi';
import { btnDangerCls, Card, EmptyState, ErrorBox, PageHeader, useStudioData } from './ui';

export default function ConversationsPage() {
  const { data, error, reload } = useStudioData(() => studioApi.listConversations());
  return (
    <div>
      <PageHeader title="Conversations" subtitle="Playground and agent conversations persisted in this workspace." actions={<Link className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-500" to="/studio/playground">New conversation</Link>} />
      <ErrorBox error={error} />
      {(data?.conversations || []).length === 0 && <EmptyState title="No conversations yet" hint="Open the AI Playground to start one." />}
      <div className="space-y-2">
        {(data?.conversations || []).map((c) => (
          <Card key={c.id} className="flex flex-wrap items-center gap-2">
            <div>
              <Link className="font-medium text-emerald-700 hover:underline dark:text-emerald-300" to="/studio/playground">{c.title || 'Untitled conversation'}</Link>
              <p className="text-xs text-slate-500">{c.updated_at ? new Date(c.updated_at).toLocaleString() : ''}{c.agent_id ? ' · agent chat' : ''}</p>
            </div>
            <button type="button" className={`${btnDangerCls} ml-auto`} onClick={async () => { if (window.confirm('Delete this conversation? Traces are kept with the conversation link removed.')) { await studioApi.deleteConversation(c.id); reload(); } }}>Delete</button>
          </Card>
        ))}
      </div>
    </div>
  );
}
