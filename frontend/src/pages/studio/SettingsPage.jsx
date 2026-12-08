import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { getMe } from '../../services/api';
import { getStudioWorkspaceId, setStudioWorkspaceId, studioApi } from '../../services/studioApi';
import { btnCls, btnDangerCls, btnGhostCls, Card, ErrorBox, Field, inputCls, PageHeader, useStudioData } from './ui';

export default function SettingsPage() {
  const navigate = useNavigate();
  const wsId = getStudioWorkspaceId();
  const { data, error, reload } = useStudioData(async () => {
    const [workspaces, members, me] = await Promise.all([
      studioApi.listWorkspaces(),
      wsId ? studioApi.listMembers(wsId).catch(() => ({ members: [] })) : Promise.resolve({ members: [] }),
      getMe().catch(() => null),
    ]);
    return { workspaces: workspaces.workspaces || [], members: members.members || [], me };
  });
  const [formError, setFormError] = useState('');
  const [busy, setBusy] = useState(false);
  const [wsName, setWsName] = useState('');
  const [memberForm, setMemberForm] = useState({ username: '', role: 'editor' });

  const guard = async (fn) => {
    setBusy(true); setFormError('');
    try { await fn(); await reload(); } catch (err) { setFormError(err.message); } finally { setBusy(false); }
  };

  const current = (data?.workspaces || []).find((w) => w.id === wsId) || data?.workspaces?.[0];
  const isOwner = current?.role === 'owner';

  return (
    <div>
      <PageHeader title="Workspace & Security" subtitle="Profile, workspace membership and roles. Provider credentials live under Providers & Credentials (encrypted, write-only). Audit events for sensitive actions are recorded server-side." />
      <ErrorBox error={formError || error} />
      <div className="grid gap-4 xl:grid-cols-2">
        <Card>
          <h2 className="mb-2 font-semibold">Profile</h2>
          {data?.me ? (
            <div className="text-sm">
              <p><span className="text-slate-500">Username:</span> {data.me.username}</p>
              <p className="mt-1"><span className="text-slate-500">User id:</span> {data.me.external_id}</p>
            </div>
          ) : <p className="text-sm text-slate-500">Could not load profile.</p>}
          <h2 className="mb-2 mt-5 font-semibold">Active workspace</h2>
          <p className="text-sm text-slate-500">{current?.name} · role: {current?.role || '—'}</p>
          {isOwner && (
            <form onSubmit={(e) => { e.preventDefault(); guard(() => studioApi.updateWorkspace(current.id, { name: wsName })); }} className="mt-3 flex gap-2">
              <input className={inputCls} value={wsName} onChange={(e) => setWsName(e.target.value)} placeholder="New workspace name" />
              <button className={btnCls} disabled={busy || !wsName.trim()}>Rename</button>
            </form>
          )}
          {isOwner && (
            <div className="mt-5 border-t border-red-100 pt-3 dark:border-red-950">
              <p className="mb-2 text-sm font-semibold text-red-700 dark:text-red-300">Danger zone</p>
              <button type="button" className={btnDangerCls} disabled={busy} onClick={() => { if (window.confirm('Delete this workspace and ALL its providers, knowledge bases, documents, conversations and traces? This cannot be undone.')) {
                guard(async () => { await studioApi.deleteWorkspace(current.id); setStudioWorkspaceId(''); navigate('/studio', { replace: true }); window.location.reload(); });
              } }}>Delete workspace</button>
            </div>
          )}
        </Card>
        <Card>
          <h2 className="mb-2 font-semibold">Members</h2>
          {(data?.members || []).map((m) => (
            <div key={m.id} className="flex flex-wrap items-center gap-2 border-b border-slate-100 py-2 text-sm last:border-0 dark:border-slate-800">
              <span className="font-medium">{m.username}</span>
              <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs dark:bg-slate-800">{m.role}</span>
              {isOwner && m.role !== 'owner' && (
                <span className="ml-auto flex gap-1">
                  <button type="button" className={btnGhostCls} onClick={() => guard(() => studioApi.updateMember(current.id, m.id, m.role === 'editor' ? 'viewer' : 'editor'))}>{m.role === 'editor' ? 'Make viewer' : 'Make editor'}</button>
                  <button type="button" className={btnDangerCls} onClick={() => { if (window.confirm(`Remove ${m.username} from this workspace?`)) guard(() => studioApi.removeMember(current.id, m.id)); }}>Remove</button>
                </span>
              )}
            </div>
          ))}
          {isOwner && (
            <form onSubmit={(e) => { e.preventDefault(); guard(async () => { await studioApi.addMember(current.id, memberForm.username, memberForm.role); setMemberForm({ username: '', role: 'editor' }); }); }} className="mt-3 space-y-2">
              <Field label="Add member by username"><input required className={inputCls} value={memberForm.username} onChange={(e) => setMemberForm({ ...memberForm, username: e.target.value })} /></Field>
              <Field label="Role">
                <select className={inputCls} value={memberForm.role} onChange={(e) => setMemberForm({ ...memberForm, role: e.target.value })}>
                  <option value="editor">editor (manage providers/KBs)</option>
                  <option value="viewer">viewer (read + chat only)</option>
                </select>
              </Field>
              <button className={btnCls} disabled={busy}>Add member</button>
            </form>
          )}
          {!isOwner && <p className="mt-2 text-xs text-slate-500">Only workspace owners can manage members.</p>}
        </Card>
      </div>
    </div>
  );
}
