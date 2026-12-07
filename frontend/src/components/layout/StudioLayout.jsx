import { useEffect, useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { getStudioWorkspaceId, setStudioWorkspaceId, studioApi } from '../../services/studioApi';

const NAV = [
  { group: 'Workspace', items: [
    { to: '/studio', label: 'Overview', end: true },
    { to: '/studio/playground', label: 'AI Playground' },
    { to: '/studio/conversations', label: 'Conversations' },
  ]},
  { group: 'AI Infrastructure', items: [
    { to: '/studio/providers', label: 'Providers & Credentials' },
    { to: '/studio/models', label: 'Models' },
  ]},
  { group: 'Knowledge', items: [
    { to: '/studio/knowledge', label: 'Knowledge Bases' },
    { to: '/studio/knowledge-documents', label: 'Documents & Jobs' },
  ]},
  { group: 'RAG Engineering', items: [
    { to: '/studio/rag', label: 'RAG Studio' },
    { to: '/studio/retrieval', label: 'Retrieval Explorer' },
    { to: '/studio/evaluation', label: 'Evaluation' },
  ]},
  { group: 'AI Development', items: [
    { to: '/studio/agents', label: 'AI Agents' },
    { to: '/studio/workflows', label: 'Workflows' },
  ]},
  { group: 'Observability', items: [
    { to: '/studio/traces', label: 'Traces' },
    { to: '/studio/analytics', label: 'Usage Analytics' },
  ]},
  { group: 'Agricultural Intelligence', items: [
    { to: '/app/chat', label: 'Farmer Assistant' },
    { to: '/app/dashboard', label: 'Farmer Dashboard' },
  ]},
  { group: 'Settings', items: [
    { to: '/studio/settings', label: 'Workspace & Security' },
  ]},
];

export function StudioLayout() {
  const [workspaces, setWorkspaces] = useState([]);
  const [workspaceId, setWorkspaceId] = useState(getStudioWorkspaceId());
  const [creating, setCreating] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    studioApi.listWorkspaces().then((data) => {
      setWorkspaces(data.workspaces || []);
      const stored = getStudioWorkspaceId();
      const stillValid = stored && (data.workspaces || []).some((w) => w.id === stored);
      if (!stillValid && data.workspaces?.[0]) {
        // Stored workspace belongs to another account/DB (or was deleted):
        // fall back to the user's first workspace instead of 404-ing forever.
        setStudioWorkspaceId(data.workspaces[0].id);
        setWorkspaceId(data.workspaces[0].id);
      }
    }).catch(() => {});
  }, []);

  const switchWorkspace = (id) => {
    setStudioWorkspaceId(id);
    setWorkspaceId(id);
    // Reload the current studio page against the new workspace.
    navigate(0);
  };

  const createWorkspace = async () => {
    const name = window.prompt('New workspace name');
    if (!name?.trim()) return;
    setCreating(true);
    try {
      const ws = await studioApi.createWorkspace(name.trim());
      setStudioWorkspaceId(ws.id);
      setWorkspaceId(ws.id);
      setWorkspaces((prev) => [...prev, ws]);
      navigate(0);
    } catch (err) {
      window.alert(err.message || 'Could not create workspace');
    } finally {
      setCreating(false);
    }
  };

  const linkCls = ({ isActive }) =>
    `block rounded-lg px-3 py-1.5 text-sm ${isActive ? 'bg-emerald-600 font-semibold text-white' : 'text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800'}`;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <div className="flex">
        <aside className="sticky top-0 hidden h-screen w-64 shrink-0 overflow-y-auto border-r border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900 md:block">
          <div className="mb-4">
            <p className="text-base font-bold">Krishi Bondhu <span className="text-emerald-600">Studio</span></p>
            <p className="text-xs text-slate-500 dark:text-slate-400">Multi-provider AI &amp; RAG platform</p>
          </div>
          <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500">Workspace</label>
          <select
            className="mb-2 w-full rounded-lg border border-slate-300 bg-white px-2 py-2 text-sm dark:border-slate-600 dark:bg-slate-800"
            value={workspaceId}
            onChange={(e) => switchWorkspace(e.target.value)}
            aria-label="Active workspace"
          >
            {workspaces.length === 0 && <option value="">My Workspace</option>}
            {workspaces.map((w) => <option key={w.id} value={w.id}>{w.name} ({w.role || 'member'})</option>)}
          </select>
          <button type="button" onClick={createWorkspace} disabled={creating} className="mb-4 w-full rounded-lg border border-dashed border-slate-300 px-3 py-1.5 text-sm font-medium hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:hover:bg-slate-800">
            + New workspace
          </button>
          <nav className="space-y-4">
            {NAV.map((section) => (
              <div key={section.group}>
                <p className="mb-1 px-3 text-[11px] font-bold uppercase tracking-wider text-slate-400">{section.group}</p>
                <div className="space-y-0.5">
                  {section.items.map((item) => (
                    <NavLink key={item.to} to={item.to} end={item.end} className={linkCls}>{item.label}</NavLink>
                  ))}
                </div>
              </div>
            ))}
          </nav>
        </aside>
        <main className="min-w-0 flex-1 px-4 py-5 sm:px-6">
          <div className="mb-4 flex flex-wrap items-center gap-2 md:hidden">
            <select
              className="rounded-lg border border-slate-300 bg-white px-2 py-2 text-sm dark:border-slate-600 dark:bg-slate-800"
              value={workspaceId}
              onChange={(e) => switchWorkspace(e.target.value)}
              aria-label="Active workspace"
            >
              {workspaces.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
            </select>
            <nav className="flex flex-wrap gap-1">
              {NAV.flatMap((s) => s.items).slice(0, 8).map((item) => (
                <NavLink key={item.to} to={item.to} end={item.end} className={({ isActive }) => `rounded-full px-3 py-1 text-xs font-medium ${isActive ? 'bg-emerald-600 text-white' : 'bg-white text-slate-600 dark:bg-slate-800 dark:text-slate-200'}`}>{item.label}</NavLink>
              ))}
            </nav>
          </div>
          <Outlet />
        </main>
      </div>
    </div>
  );
}

export default StudioLayout;
