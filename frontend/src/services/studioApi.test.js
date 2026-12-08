import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { getStudioWorkspaceId, setStudioWorkspaceId, studioApi, studioRequest } from './studioApi.js';

function installLocalStorageStub() {
  const store = new Map();
  const stub = {
    getItem: (k) => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => store.set(k, String(v)),
    removeItem: (k) => store.delete(k),
    clear: () => store.clear(),
  };
  vi.stubGlobal('localStorage', stub);
  return stub;
}

describe('studioApi', () => {
  beforeEach(() => {
    installLocalStorageStub().clear();
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('stores and reads the selected workspace id', () => {
    expect(getStudioWorkspaceId()).toBe('');
    setStudioWorkspaceId('ws-123');
    expect(getStudioWorkspaceId()).toBe('ws-123');
    setStudioWorkspaceId('');
    expect(getStudioWorkspaceId()).toBe('');
  });

  it('sends Authorization and X-Workspace-Id headers', async () => {
    localStorage.setItem('kb_auth_token', 'token-abc');
    setStudioWorkspaceId('ws-9');
    const fetchMock = vi.fn(async () => ({
      ok: true,
      text: async () => JSON.stringify({ workspaces: [] }),
    }));
    vi.stubGlobal('fetch', fetchMock);
    const data = await studioApi.listWorkspaces();
    expect(data.workspaces).toEqual([]);
    const [, init] = fetchMock.mock.calls[0];
    expect(init.headers.Authorization).toBe('Bearer token-abc');
    expect(init.headers['X-Workspace-Id']).toBe('ws-9');
  });

  it('surfaces server detail messages as errors', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({
      ok: false,
      status: 400,
      statusText: 'Bad Request',
      text: async () => JSON.stringify({ detail: 'Workspace not found' }),
    })));
    await expect(studioRequest('GET', '/api/tracez')).rejects.toThrow('Workspace not found');
  });

  it('serializes JSON bodies for POST requests', async () => {
    const fetchMock = vi.fn(async () => ({
      ok: true,
      text: async () => JSON.stringify({ id: 'p1' }),
    }));
    vi.stubGlobal('fetch', fetchMock);
    await studioApi.createProvider({ name: 'Mock', provider_type: 'mock' });
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toContain('/api/providers');
    expect(init.method).toBe('POST');
    expect(JSON.parse(init.body)).toEqual({ name: 'Mock', provider_type: 'mock' });
  });
});
