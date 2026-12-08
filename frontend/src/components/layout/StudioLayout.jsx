import { useEffect, useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { getStudioWorkspaceId, setStudioWorkspaceId, studioApi } from '../../services/studioApi';
import {
  Activity, BarChart, BookOpen, Bot, Chat, Cpu, FileText, Gauge, Home, Layers,
  Search, Server, ShieldCheck, Sprout, Workflow,
} from '../ui/Icons.jsx';

const NAV = [
  { group: 'Workspace', items: [
    { to: '/studio', label: 'Overview', icon: Gauge, end: true },
    { to: '/studio/playground', label: 'Playground', icon: Chat },
    { to: '/studio/conversations', label: 'Conversations', icon: Bot },
  ]},
  { group: 'Knowledge Operations', items: [
    { to: '/studio/knowledge', label: 'Knowledge Bases', icon: BookOpen },
    { to: '/studio/knowledge-documents', label: 'Documents & Jobs', icon: FileText },
    { to: '/studio/evaluation', label: 'Evaluation', icon: BarChart },
    { to: '/studio/feedback', label: 'Farmer Feedback', icon: Chat },
    { to: '/studio/knowledge-intelligence', label: 'Knowledge Intelligence', icon: Search },
  ]},
  { group: 'RAG Engineering', items: [
    { to: '/studio/rag', label: 'RAG Studio', icon: Layers },
    { to: '/studio/retrieval', label: 'Retrieval Explorer', icon: Search },
  ]},
  { group: 'AI Infrastructure', items: [
    { to: '/studio/providers', label: 'Providers & Credentials', icon: Server },
    { to: '/studio/models', label: 'Models', icon: Cpu },
  ]},
  { group: 'Agents & Automation', items: [
    { to: '/studio/agents', label: 'AI Agents', icon: Bot },
    { to: '/studio/workflows', label: 'Workflows', icon: Workflow },
  ]},
  { group: 'Observability', items: [
    { to: '/studio/traces', label: 'Traces', icon: Activity },
    { to: '/studio/analytics', label: 'Usage Analytics', icon: BarChart },
  ]},
  { group: 'Farmer Product', items: [
    { to: '/app/chat', label: 'Farmer Assistant', icon: Sprout },
    { to: '/app/dashboard', label: 'Farmer Dashboard', icon: Home },
  ]},
  { group: 'Settings', items: [
    { to: '/studio/settings', label: 'Workspace & Security', icon: ShieldCheck },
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
    `flex items-center gap-2 rounded-btn px-3 py-2 text-caption font-medium transition-colors duration-fast ${
      isActive
        ? 'bg-primary text-white shadow-sm'
        : 'text-text-secondary hover:bg-primary-50 hover:text-primary-dark'
    }`;

  return (
    <div className="min-h-screen bg-bg text-text-primary">
      <div className="flex">
        <aside className="sticky top-0 hidden h-screen w-64 shrink-0 overflow-y-auto border-r border-border bg-surface p-4 md:block">
          <div className="mb-4">
            <p className="flex items-center gap-1.5 text-body-lg font-bold">
              <Sprout size={18} className="text-primary" aria-hidden="true" />
              Krishi <span className="text-primary">Studio</span>
            </p>
            <p className="text-micro text-text-tertiary">Agricultural knowledge operations</p>
          </div>
          <label className="mb-1 block text-micro font-semibold uppercase tracking-wide text-text-tertiary" htmlFor="studio-workspace">
            Workspace
          </label>
          <select
            id="studio-workspace"
            className="mb-2 w-full rounded-input border border-border bg-surface px-2 py-2 text-caption"
            value={workspaceId}
            onChange={(e) => switchWorkspace(e.target.value)}
          >
            {workspaces.length === 0 && <option value="">My Workspace</option>}
            {workspaces.map((w) => <option key={w.id} value={w.id}>{w.name} ({w.role || 'member'})</option>)}
          </select>
          <button
            type="button"
            onClick={createWorkspace}
            disabled={creating}
            className="mb-4 w-full rounded-btn border border-dashed border-border-strong px-3 py-1.5 text-caption font-medium hover:bg-primary-50 disabled:opacity-50"
          >
            + New workspace
          </button>
          <nav className="space-y-4" aria-label="Studio sections">
            {NAV.map((section) => (
              <div key={section.group}>
                <p className="mb-1 px-3 text-[10px] font-bold uppercase tracking-wider text-text-tertiary">{section.group}</p>
                <div className="space-y-0.5">
                  {section.items.map((item) => {
                    const Icon = item.icon;
                    return (
                      <NavLink key={item.to} to={item.to} end={item.end} className={linkCls}>
                        <Icon size={16} aria-hidden="true" />
                        {item.label}
                      </NavLink>
                    );
                  })}
                </div>
              </div>
            ))}
          </nav>
        </aside>
        <main className="min-w-0 flex-1 px-4 py-5 sm:px-6">
          <div className="mb-4 flex flex-wrap items-center gap-2 md:hidden">
            <select
              className="rounded-input border border-border bg-surface px-2 py-2 text-caption"
              value={workspaceId}
              onChange={(e) => switchWorkspace(e.target.value)}
              aria-label="Active workspace"
            >
              {workspaces.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
            </select>
            {/* Horizontally scrollable so every studio section stays reachable
                on a phone (previously only the first 8 were rendered). */}
            <nav className="flex gap-1 overflow-x-auto pb-1" aria-label="Studio sections">
              {NAV.flatMap((s) => s.items).map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  className={({ isActive }) => `shrink-0 rounded-pill px-3 py-1 text-micro font-medium ${isActive ? 'bg-primary text-white' : 'border border-border bg-surface text-text-secondary'}`}
                >
                  {item.label}
                </NavLink>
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
