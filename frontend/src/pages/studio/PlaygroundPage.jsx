import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import ReactMarkdown from 'react-markdown';
import { studioApi } from '../../services/studioApi';
import { btnCls, Card, EmptyState, ErrorBox, Field, formatTokenUsage, inputCls, PageHeader, useStudioData } from './ui';

export default function PlaygroundPage() {
  const boot = useStudioData(async () => {
    const [cfgs, agents, models, convs] = await Promise.all([
      studioApi.listRagConfigs(), studioApi.listAgents(), studioApi.listModels('chat'), studioApi.listConversations(),
    ]);
    return { configs: cfgs.rag_configurations || [], agents: agents.agents || [], chatModels: models.models || [], conversations: convs.conversations || [] };
  });
  const [convId, setConvId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [newRag, setNewRag] = useState('');
  const [newAgent, setNewAgent] = useState('');
  const [compareIds, setCompareIds] = useState([]);
  const [compareText, setCompareText] = useState('');
  const [compareResults, setCompareResults] = useState(null);

  useEffect(() => {
    if (!convId && boot.data?.conversations?.[0]) {
      openConversation(boot.data.conversations[0].id);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [boot.data]);

  const openConversation = async (id) => {
    setConvId(id); setError('');
    try {
      const conv = await studioApi.getConversation(id);
      setMessages(conv.messages || []);
    } catch (err) { setError(err.message); }
  };

  const createConversation = async () => {
    setError('');
    try {
      const conv = await studioApi.createConversation({
        rag_config_id: newRag || undefined, agent_id: newAgent || undefined,
      });
      setConvId(conv.id); setMessages([]);
      boot.reload();
    } catch (err) { setError(err.message); }
  };

  const send = async (e) => {
    e.preventDefault();
    if (!convId || !input.trim()) return;
    const text = input.trim();
    setInput(''); setBusy(true); setError('');
    setMessages((prev) => [...prev, { role: 'user', content: text }]);
    try {
      const res = await studioApi.chat(convId, { message: text });
      setMessages((prev) => [...prev, {
        role: 'assistant', content: res.answer, sources: res.citations,
        trace_id: res.trace_id, token_usage: res.token_usage, latency_ms: res.latency_ms,
      }]);
    } catch (err) {
      setError(err.message || 'Generation failed (see trace)');
      setMessages((prev) => [...prev.slice(0, -1), { role: 'user', content: text }]);
    } finally { setBusy(false); }
  };

  const runCompare = async (e) => {
    e.preventDefault();
    setBusy(true); setError(''); setCompareResults(null);
    try {
      const res = await studioApi.compare({
        message: compareText, model_config_ids: compareIds,
      });
      setCompareResults(res.results || []);
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  };

  const toggleCompare = (id) => setCompareIds((prev) => prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id].slice(0, 5));

  return (
    <div>
      <PageHeader title="AI Playground" subtitle="Chat with your knowledge bases through saved RAG configurations or agents. Every exchange is traced — open the trace id to inspect retrieval, timing and usage." />
      <ErrorBox error={error || boot.error} />
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[300px_minmax(0,1fr)]">
        <div className="space-y-3 min-w-0">
          <Card>
            <h2 className="mb-2 font-semibold">New conversation</h2>
            <div className="space-y-2">
              <Field label="RAG configuration">
                <select className={inputCls} value={newRag} onChange={(e) => setNewRag(e.target.value)}>
                  <option value="">Workspace defaults</option>
                  {(boot.data?.configs || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              </Field>
              <Field label="Agent">
                <select className={inputCls} value={newAgent} onChange={(e) => setNewAgent(e.target.value)}>
                  <option value="">None (plain RAG chat)</option>
                  {(boot.data?.agents || []).map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
                </select>
              </Field>
              <button type="button" className={btnCls} onClick={createConversation}>Start conversation</button>
            </div>
          </Card>
          <Card>
            <h2 className="mb-2 font-semibold">Conversations</h2>
            {(boot.data?.conversations || []).length === 0 && <p className="text-sm text-slate-500">None yet.</p>}
            {(boot.data?.conversations || []).map((c) => (
              <button key={c.id} type="button" onClick={() => openConversation(c.id)} className={`block w-full truncate rounded-lg px-2 py-1.5 text-left text-sm ${c.id === convId ? 'bg-emerald-50 font-semibold dark:bg-emerald-950' : 'hover:bg-slate-50 dark:hover:bg-slate-800'}`}>
                {c.title || 'Untitled conversation'}
              </button>
            ))}
          </Card>
          <Card>
            <h2 className="mb-2 font-semibold">Model comparison</h2>
            <p className="mb-2 text-xs text-slate-500">Same question, multiple models side by side. Latency and tokens are measured/reported per model; cost appears only with user-supplied pricing.</p>
            <form onSubmit={runCompare} className="space-y-2">
              <div className="space-y-1">
                {(boot.data?.chatModels || []).map((m) => (
                  <label key={m.id} className="flex items-center gap-2 text-sm"><input type="checkbox" checked={compareIds.includes(m.id)} onChange={() => toggleCompare(m.id)} />{m.display_name}</label>
                ))}
                {(boot.data?.chatModels || []).length === 0 && <p className="text-xs text-slate-500">No chat models configured.</p>}
              </div>
              <Field label="Question"><textarea required rows={2} className={inputCls} value={compareText} onChange={(e) => setCompareText(e.target.value)} /></Field>
              <button className={btnCls} disabled={busy || compareIds.length === 0}>Compare</button>
            </form>
            {compareResults && (
              <div className="mt-3 space-y-2">
                {compareResults.map((r) => (
                  <div key={r.model_config_id} className="rounded-lg border border-slate-200 p-3 text-sm dark:border-slate-700">
                    <p className="font-semibold">{r.display_name || r.model_config_id}</p>
                    {r.ok ? (
                      <>
                        <div className="mt-1 overflow-x-auto [&_p]:my-1 [&_strong]:font-semibold [&_li]:ml-5 [&_li]:list-disc"><ReactMarkdown>{r.answer}</ReactMarkdown></div>
                        <p className="mt-1 text-xs text-slate-500">
                          latency {r.latency_ms ?? '—'}ms · {formatTokenUsage(r.token_usage)} ·
                          est. cost {r.estimated_cost ?? 'unknown (no pricing configured)'} · citations {(r.citations || []).length}{' '}
                          {r.trace_id && <Link className="text-emerald-600 hover:underline" to={`/studio/traces?trace=${r.trace_id}`}>trace</Link>}
                        </p>
                      </>
                    ) : <p className="mt-1 text-red-600 dark:text-red-300">{r.error}</p>}
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>

        <Card className="flex min-h-[520px] flex-col min-w-0">
          {messages.length === 0 && <EmptyState title="No messages yet" hint={convId ? 'Ask a question about your documents below.' : 'Start a conversation on the left first.'} />}
          <div className="flex-1 space-y-3 overflow-y-auto pr-1">
            {messages.map((m, i) => (
              <div key={m.id || i} className={m.role === 'user' ? 'ml-auto max-w-[85%]' : 'mr-auto max-w-[92%]'}>
                <div className={`rounded-2xl px-4 py-3 text-sm ${m.role === 'user' ? 'bg-emerald-600 text-white' : 'bg-slate-100 text-slate-900 dark:bg-slate-800 dark:text-slate-100'}`}>
                  {m.role === 'assistant' ? (
                    <div className="overflow-x-auto whitespace-normal [overflow-wrap:anywhere] [&_table]:my-2 [&_table]:border-collapse [&_td]:border [&_td]:border-slate-300 [&_td]:px-2 [&_td]:py-1 dark:[&_td]:border-slate-600 [&_th]:border [&_th]:border-slate-300 [&_th]:px-2 [&_th]:py-1 dark:[&_th]:border-slate-600 [&_h1]:mb-2 [&_h1]:text-base [&_h1]:font-bold [&_h2]:mb-1 [&_h2]:mt-3 [&_h2]:font-bold [&_h3]:mt-2 [&_h3]:font-semibold [&_li]:ml-5 [&_li]:list-disc [&_ol_li]:list-decimal [&_p]:my-1 [&_strong]:font-semibold">
                      <ReactMarkdown>{m.content}</ReactMarkdown>
                    </div>
                  ) : (
                    <p className="whitespace-pre-wrap">{m.content}</p>
                  )}
                </div>
                {m.role === 'assistant' && (
                  <div className="mt-1 space-y-1 text-xs text-slate-500">
                    {(m.sources || []).map((s) => (
                      <p key={s.chunk_id}>[{s.index}] {s.document_title} — score {s.score} <span className="line-clamp-1 inline">{s.snippet}</span></p>
                    ))}
                    <p>
                      {m.token_usage ? `${formatTokenUsage(m.token_usage)} · ` : ''}{m.latency_ms ? `${m.latency_ms}ms · ` : ''}
                      {m.trace_id && <Link className="text-emerald-600 hover:underline" to={`/studio/traces?trace=${m.trace_id}`}>inspect trace</Link>}
                    </p>
                  </div>
                )}
              </div>
            ))}
          </div>
          <form onSubmit={send} className="mt-3 flex gap-2 border-t border-slate-100 pt-3 dark:border-slate-800">
            <input className={inputCls} value={input} onChange={(e) => setInput(e.target.value)} placeholder={convId ? 'Ask about your knowledge base…' : 'Start a conversation first'} disabled={!convId || busy} />
            <button type="submit" className={btnCls} disabled={!convId || busy || !input.trim()}>{busy ? 'Thinking…' : 'Send'}</button>
          </form>
        </Card>
      </div>
    </div>
  );
}
