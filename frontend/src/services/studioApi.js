/**
 * Studio (platform) API client.
 *
 * Talks to the workspace-scoped platform endpoints. The active workspace is
 * sent as X-Workspace-Id (managed by StudioLayout and stored in localStorage);
 * when unset the backend falls back to the user's default workspace.
 */

const API_BASE = import.meta.env.VITE_API_BASE || '';

export function getStudioWorkspaceId() {
  return localStorage.getItem('kb_studio_workspace') || '';
}

export function setStudioWorkspaceId(id) {
  if (id) localStorage.setItem('kb_studio_workspace', id);
  else localStorage.removeItem('kb_studio_workspace');
}

function headers(isForm = false) {
  const h = {};
  const token = localStorage.getItem('kb_auth_token');
  if (token) h.Authorization = `Bearer ${token}`;
  const ws = getStudioWorkspaceId();
  if (ws) h['X-Workspace-Id'] = ws;
  h['X-KB-Lang'] = localStorage.getItem('kb_lang') || 'en';
  if (!isForm) h['Content-Type'] = 'application/json';
  return h;
}

async function studioFetch(method, path, { body, isForm = false, signal } = {}, includeWorkspace = true) {
  const h = headers(isForm);
  if (!includeWorkspace) delete h['X-Workspace-Id'];
  return fetch(`${API_BASE}${path}`, {
    method,
    headers: h,
    body: body ? (isForm ? body : JSON.stringify(body)) : undefined,
    signal,
  });
}

export async function studioRequest(method, path, { body, isForm = false, signal } = {}) {
  let res = await studioFetch(method, path, { body, isForm, signal }, true);
  // Self-heal stale workspace selection: a workspace id persisted from a
  // previous account/DB yields 404 "Workspace not found" on every call.
  // Clear it and retry once without the header (backend picks the default).
  if (res.status === 404 && getStudioWorkspaceId()) {
    const probe = res.clone();
    const probeText = await probe.text().catch(() => '');
    if (probeText.includes('Workspace not found')) {
      setStudioWorkspaceId('');
      res = await studioFetch(method, path, { body, isForm, signal }, false);
    }
  }
  let data = null;
  const text = await res.text();
  if (text) {
    try { data = JSON.parse(text); } catch { data = text; }
  }
  if (!res.ok) {
    let message = `API Error ${res.status}`;
    const detail = data?.detail;
    if (typeof detail === 'string') message = detail;
    else if (detail?.message) message = detail.message;
    else if (Array.isArray(detail)) message = detail.map((d) => d.msg || JSON.stringify(d)).join(', ');
    else if (data?.error) message = data.error;
    const err = new Error(message);
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

export const studioApi = {
  // Workspaces
  listWorkspaces: () => studioRequest('GET', '/api/workspaces'),
  createWorkspace: (name) => studioRequest('POST', '/api/workspaces', { body: { name } }),
  updateWorkspace: (id, body) => studioRequest('PATCH', `/api/workspaces/${id}`, { body }),
  deleteWorkspace: (id) => studioRequest('DELETE', `/api/workspaces/${id}`),
  listMembers: (id) => studioRequest('GET', `/api/workspaces/${id}/members`),
  addMember: (id, username, role) => studioRequest('POST', `/api/workspaces/${id}/members`, { body: { username, role } }),
  updateMember: (id, memberId, role) => studioRequest('PATCH', `/api/workspaces/${id}/members/${memberId}`, { body: { role } }),
  removeMember: (id, memberId) => studioRequest('DELETE', `/api/workspaces/${id}/members/${memberId}`),

  // Providers & models
  presets: () => studioRequest('GET', '/api/presets'),
  listProviders: () => studioRequest('GET', '/api/providers'),
  createProvider: (body) => studioRequest('POST', '/api/providers', { body }),
  updateProvider: (id, body) => studioRequest('PATCH', `/api/providers/${id}`, { body }),
  deleteProvider: (id) => studioRequest('DELETE', `/api/providers/${id}`),
  testProvider: (id) => studioRequest('POST', `/api/providers/${id}/test-connection`),
  discoverModels: (id) => studioRequest('POST', `/api/providers/${id}/discover-models`),
  listModels: (role) => studioRequest('GET', `/api/models${role ? `?role=${encodeURIComponent(role)}` : ''}`),
  createModel: (body) => studioRequest('POST', '/api/models', { body }),
  updateModel: (id, body) => studioRequest('PATCH', `/api/models/${id}`, { body }),
  deleteModel: (id) => studioRequest('DELETE', `/api/models/${id}`),

  // Knowledge
  listKBs: (archived) => studioRequest('GET', `/api/knowledge-bases${archived === undefined ? '' : `?archived=${archived}`}`),
  createKB: (body) => studioRequest('POST', '/api/knowledge-bases', { body }),
  getKB: (id) => studioRequest('GET', `/api/knowledge-bases/${id}`),
  updateKB: (id, body) => studioRequest('PATCH', `/api/knowledge-bases/${id}`, { body }),
  deleteKB: (id) => studioRequest('DELETE', `/api/knowledge-bases/${id}`),
  listDocuments: (kbId) => studioRequest('GET', `/api/knowledge-bases/${kbId}/documents?page_size=100`),
  uploadDocument: (kbId, file) => {
    const form = new FormData();
    form.append('file', file);
    return studioRequest('POST', `/api/knowledge-bases/${kbId}/documents/upload`, { body: form, isForm: true });
  },
  createTextDocument: (kbId, title, text) => studioRequest('POST', `/api/knowledge-bases/${kbId}/documents/text`, { body: { title, text } }),
  createUrlDocument: (kbId, url, title) => studioRequest('POST', `/api/knowledge-bases/${kbId}/documents/url`, { body: { url, title } }),
  replaceDocument: (docId, file) => {
    const form = new FormData();
    form.append('file', file);
    return studioRequest('POST', `/api/documents/${docId}/replace`, { body: form, isForm: true });
  },
  reindexDocument: (docId) => studioRequest('POST', `/api/documents/${docId}/reindex`),
  reviewDocument: (docId, review_status, review_note) => studioRequest('PATCH', `/api/documents/${docId}/review`, { body: { review_status, review_note } }),
  deleteDocument: (docId) => studioRequest('DELETE', `/api/documents/${docId}`),
  kbIntelligence: (kbId) => studioRequest('GET', `/api/knowledge-bases/${kbId}/intelligence`),

  // Farmer feedback (knowledge loop)
  listFeedback: (params = '') => studioRequest('GET', `/api/feedback${params}`),
  resolveFeedback: (id, status = 'resolved') => studioRequest('PATCH', `/api/feedback/${id}`, { body: { status } }),
  listJobs: (kbId) => studioRequest('GET', `/api/ingestion-jobs?page_size=100${kbId ? `&knowledge_base_id=${encodeURIComponent(kbId)}` : ''}`),
  retryJob: (id) => studioRequest('POST', `/api/ingestion-jobs/${id}/retry`),

  // RAG + playground
  listRagConfigs: () => studioRequest('GET', '/api/rag-configurations'),
  createRagConfig: (body) => studioRequest('POST', '/api/rag-configurations', { body }),
  deleteRagConfig: (id) => studioRequest('DELETE', `/api/rag-configurations/${id}`),
  retrieve: (body) => studioRequest('POST', '/api/rag/retrieve', { body }),
  listConversations: () => studioRequest('GET', '/api/playground/conversations?page_size=100'),
  createConversation: (body) => studioRequest('POST', '/api/playground/conversations', { body }),
  getConversation: (id) => studioRequest('GET', `/api/playground/conversations/${id}`),
  deleteConversation: (id) => studioRequest('DELETE', `/api/playground/conversations/${id}`),
  chat: (convId, body) => studioRequest('POST', `/api/playground/conversations/${convId}/chat`, { body }),
  compare: (body) => studioRequest('POST', '/api/playground/compare', { body }),

  // Agents
  listAgents: () => studioRequest('GET', '/api/agents'),
  listAgentTemplates: () => studioRequest('GET', '/api/agents/templates'),
  seedAgentTemplates: () => studioRequest('POST', '/api/agents/templates/seed'),
  createAgent: (body) => studioRequest('POST', '/api/agents', { body }),
  updateAgent: (id, body) => studioRequest('PATCH', `/api/agents/${id}`, { body }),
  deleteAgent: (id) => studioRequest('DELETE', `/api/agents/${id}`),

  // Evaluations
  listDatasets: () => studioRequest('GET', '/api/evaluation-datasets'),
  createDataset: (name, description) => studioRequest('POST', '/api/evaluation-datasets', { body: { name, description } }),
  seedBengaliDataset: () => studioRequest('POST', '/api/evaluation-datasets/seed-bengali-agriculture'),
  listItems: (datasetId) => studioRequest('GET', `/api/evaluation-datasets/${datasetId}/items?page_size=100`),
  createItem: (datasetId, body) => studioRequest('POST', `/api/evaluation-datasets/${datasetId}/items`, { body }),
  createRun: (datasetId, body) => studioRequest('POST', `/api/evaluation-datasets/${datasetId}/runs`, { body }),
  listRuns: () => studioRequest('GET', '/api/evaluation-runs?page_size=100'),
  getRun: (id) => studioRequest('GET', `/api/evaluation-runs/${id}`),

  // Workflows
  listWorkflows: () => studioRequest('GET', '/api/workflows'),
  createWorkflow: (body) => studioRequest('POST', '/api/workflows', { body }),
  updateWorkflow: (id, body) => studioRequest('PATCH', `/api/workflows/${id}`, { body }),
  deleteWorkflow: (id) => studioRequest('DELETE', `/api/workflows/${id}`),
  executeWorkflow: (id, inputs) => studioRequest('POST', `/api/workflows/${id}/execute`, { body: { inputs } }),
  listExecutions: (id) => studioRequest('GET', `/api/workflows/${id}/executions?page_size=50`),
  nodeTypes: () => studioRequest('GET', '/api/workflows/node-types'),

  // Observability
  listTraces: (params = '') => studioRequest('GET', `/api/traces?page_size=100${params}`),
  getTrace: (id) => studioRequest('GET', `/api/traces/${id}`),
  purgeTraces: (olderThanDays) => studioRequest('POST', '/api/traces/purge', { body: { older_than_days: olderThanDays } }),
  analytics: () => studioRequest('GET', '/api/analytics/overview'),
};

export function workspaceQuery() {
  const ws = getStudioWorkspaceId();
  return ws ? { 'X-Workspace-Id': ws } : {};
}
