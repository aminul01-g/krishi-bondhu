import { useState, useRef, useCallback, useEffect } from 'react';
import ReactMarkdown from 'react-markdown';
import { useTranslation } from 'react-i18next';
import { streamChat, postUploadAudio, postUploadImage, postFeedback, getConversations } from '../services/api';
import { useGeolocation } from '../hooks/useGeolocation';
import { Spinner } from '../components/shared/LoadingStates';
import { Alert, Bot, CheckCircle, ExternalLink, Globe, MapPin, Mic, Paperclip, Pause, Send, Square, ThumbsDown, ThumbsUp, Volume2, VolumeX, X, XCircle } from '../components/ui/Icons.jsx';

const FEEDBACK_REASONS = [
  { value: 'wrong', label: 'Wrong' },
  { value: 'unsafe', label: 'Unsafe advice' },
  { value: 'unclear', label: 'Unclear' },
  { value: 'not_local', label: 'Not for my area/season' },
  { value: 'other', label: 'Other' },
];

/* ─────────────────────────────────────────────
   Sound-wave animation (3 CSS bars)
   Shown on the playing message bubble
───────────────────────────────────────────── */
function SoundWave() {
  return (
    <span className="sound-wave" aria-hidden="true">
      <span className="bar" style={{ '--delay': '0s' }} />
      <span className="bar" style={{ '--delay': '0.15s' }} />
      <span className="bar" style={{ '--delay': '0.3s' }} />
    </span>
  );
}

/* ─────────────────────────────────────────────
   One-time TTS onboarding banner
───────────────────────────────────────────── */
function TtsBanner({ onEnable, onDismiss }) {
  return (
    <div className="tts-banner" role="alert">
      <span className="tts-banner__icon" aria-hidden="true"><Volume2 size={18} /></span>
      <span className="tts-banner__text">
        KrishiBondhu can read replies aloud. Tap to enable.
      </span>
      <div className="tts-banner__actions">
        <button
          id="tts-banner-enable"
          className="tts-banner__btn tts-banner__btn--enable"
          onClick={onEnable}
        >
          Enable
        </button>
        <button
          id="tts-banner-dismiss"
          className="tts-banner__btn tts-banner__btn--dismiss"
          onClick={onDismiss}
        >
          Dismiss
        </button>
      </div>
    </div>
  );
}

/* ─────────────────────────────────────────────
   "Context used" / Sources side panel
   Honest scaffold: the backend does not yet stream
   citation/tool events, so we show the signals that
   were actually sent to the assistant (GPS + language)
   and a clear note. The `sources` array is the
   extension point for real provenance once the backend
   begins emitting `citation` / `tool` SSE events.
───────────────────────────────────────────── */
function SourcesPanel({ onClose, sources, tools, lat, lon, langLabel }) {
  const { t } = useTranslation();
  const hasGps = lat != null && lon != null;
  return (
    <aside
      className="fixed inset-x-3 bottom-24 top-20 z-50 flex flex-col overflow-y-auto rounded-card bg-surface p-4 shadow-elevated
                 lg:static lg:inset-auto lg:z-auto lg:w-80 lg:flex-shrink-0 lg:rounded-card lg:shadow-card"
      aria-label="Context used"
    >
      <div className="flex items-center justify-between mb-3">
        <h3 className="font-semibold text-sm text-text-primary flex items-center gap-1.5">
          <Bot size={16} /> {t('chat.context') || 'Context used'}
        </h3>
        <button
          onClick={onClose}
          className="flex h-9 w-9 items-center justify-center rounded-full text-text-secondary hover:bg-primary-50 hover:text-text-primary"
          title="Close context panel"
          aria-label="Close context panel"
        >
          <X size={16} />
        </button>
      </div>

      {/* Signals actually sent to the model */}
      <section className="mb-4">
        <h4 className="text-xs uppercase tracking-wide text-text-secondary mb-2">
          Signals sent
        </h4>
        <ul className="space-y-2 text-sm">
          <li className="flex items-start gap-2">
            <span aria-hidden="true" className="mt-0.5 text-text-tertiary"><MapPin size={15} /></span>
            <span>
              {hasGps ? (
                <span className="font-medium text-text-primary">
                  GPS: {Number(lat).toFixed(4)}, {Number(lon).toFixed(4)}
                </span>
              ) : (
                <span className="text-text-secondary">GPS: not shared</span>
              )}
            </span>
          </li>
          <li className="flex items-start gap-2">
            <span aria-hidden="true" className="mt-0.5 text-text-tertiary"><Globe size={15} /></span>
            <span>
              <span className="font-medium text-text-primary">Language: </span>
              <span className="text-text-secondary">{langLabel}</span>
            </span>
          </li>
        </ul>
      </section>

      {/* Citations — populated by the backend's `citation` SSE events */}
      <section className="mb-4">
        <h4 className="text-xs uppercase tracking-wide text-text-secondary mb-2">
          Sources cited
        </h4>
        {sources.length === 0 ? (
          <p className="text-sm text-text-secondary leading-relaxed">
            Cited sources will appear here as the assistant gathers them.
          </p>
        ) : (
          <ul className="space-y-2 text-sm">
            {sources.map((s, i) => (
              <li key={i} className="rounded-lg bg-bg px-3 py-2">
                {s.url ? (
                  <a
                    href={s.url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
                  >
                    <ExternalLink size={13} /> {s.title}
                  </a>
                ) : (
                  <div className="font-medium text-text-primary">{s.title}</div>
                )}
                {s.detail && (
                  <div className="text-text-secondary text-xs mt-0.5">{s.detail}</div>
                )}
                {(s.trust_level || s.authority) && (
                  <div className="mt-1 flex flex-wrap items-center gap-1 text-[10px]">
                    {s.trust_level && (
                      <span className="rounded-pill bg-primary-50 px-1.5 py-px font-bold text-primary-dark">{s.trust_level}</span>
                    )}
                    {s.authority && <span className="text-text-tertiary">{s.authority}</span>}
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* Tools used — populated by the backend's `tool` SSE events */}
      <section>
        <h4 className="text-xs uppercase tracking-wide text-text-secondary mb-2">
          Tools used
        </h4>
        {tools.length === 0 ? (
          <p className="text-sm text-text-secondary leading-relaxed">
            Live farm tools used to ground the answer will appear here.
          </p>
        ) : (
          <ul className="space-y-2 text-sm">
            {tools.map((tl, i) => (
              <li key={i} className="rounded-lg bg-bg px-3 py-2">
                <div className="flex items-center gap-1.5">
                  <span aria-hidden="true" className={tl.called ? 'text-success' : 'text-warning'}>
                    {tl.called ? <CheckCircle size={14} /> : <XCircle size={14} />}
                  </span>
                  <span className="font-medium text-text-primary">{tl.name}</span>
                </div>
                {tl.called && tl.summary && (
                  <div className="text-text-secondary text-xs mt-0.5">{tl.summary}</div>
                )}
                {!tl.called && tl.error && (
                  <div className="text-text-secondary text-xs mt-0.5">not run: {tl.error}</div>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
    </aside>
  );
}

/* ─────────────────────────────────────────────
   ChatPage
───────────────────────────────────────────── */

/* ─── Blinking cursor animation (injected once into <head>) ─────────────── */
const CURSOR_STYLE_ID = 'kb-stream-cursor-style';
if (typeof document !== 'undefined' && !document.getElementById(CURSOR_STYLE_ID)) {
  const style = document.createElement('style');
  style.id = CURSOR_STYLE_ID;
  style.textContent = `
    @keyframes kb-blink {
      0%, 100% { opacity: 1; }
      50%       { opacity: 0; }
    }
    .kb-streaming-cursor::after {
      content: '|';
      display: inline-block;
      margin-left: 1px;
      animation: kb-blink 0.8s step-start infinite;
      color: inherit;
      font-weight: 400;
    }
  `;
  document.head.appendChild(style);
}

/* Suggested starter prompts for the empty state (works in either language). */
const STARTER_PROMPTS = [
  'আমার ধানের গাছ হলুদ হয়ে যাচ্ছে, কী করব?',
  'আজকের আবহাওয়া কেমন থাকবে?',
  'বাজারে টমেটোর সাম্প্রতিক দাম কত?',
  'What fertilizer should I use for boro rice?',
];

export default function ChatPage() {
  const { t, i18n } = useTranslation();
  const { lat, lon } = useGeolocation();

  // ── State ──────────────────────────────────
  const [messages, setMessages] = useState([
    { role: 'assistant', content: t('chat.welcome'), ts: Date.now(), tts_path: null },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [recording, setRecording] = useState(false);
  const [micError, setMicError] = useState('');
  // Farmer feedback: index -> 'sending' | 'sent'; a draft holds the reason form.
  const [feedback, setFeedback] = useState({});
  const [feedbackDraft, setFeedbackDraft] = useState(null);
  const [feedbackError, setFeedbackError] = useState('');

  // Provenance extension point — populated by `citation` / `tool` SSE events
  // streamed from the backend. Never populated with fabricated data.
  const [sources, setSources] = useState([]);
  const [toolsUsed, setToolsUsed] = useState([]);

  // Collapsible "Context used" side panel. Open by default only where there is
  // room for it; on phones it would otherwise cover the conversation.
  const [showSources, setShowSources] = useState(
    () => typeof window !== 'undefined' && window.innerWidth >= 1024,
  );

  // Online/offline awareness (graceful offline state)
  const [offline, setOffline] = useState(
    typeof navigator !== 'undefined' ? !navigator.onLine : false
  );

  // TTS preference: read from localStorage, default true
  const [ttsEnabled, setTtsEnabled] = useState(() => {
    const stored = localStorage.getItem('kb_tts_enabled');
    return stored === null ? true : stored === 'true';
  });

  // Show onboarding banner only once (null = not shown yet, if key absent)
  const [showBanner, setShowBanner] = useState(
    () => localStorage.getItem('kb_tts_enabled') === null
  );

  // Which message index is currently playing
  const [playingIdx, setPlayingIdx] = useState(null);

  // ── Refs ───────────────────────────────────
  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const fileInputRef = useRef(null);
  const bottomRef = useRef(null);
  const audioRef = useRef(null); // single Audio instance reused

  // ── Helpers ────────────────────────────────

  /** Human-readable label for the currently selected UI language. */
  const getLangLabel = useCallback(() => {
    const code = (i18n.language || localStorage.getItem('kb_lang') || 'bn')
      .toLowerCase();
    if (code.startsWith('bn')) return 'বাংলা (Bengali)';
    if (code.startsWith('en')) return 'English';
    return code.toUpperCase();
  }, [i18n.language]);

  const persistTts = (val) => {
    setTtsEnabled(val);
    localStorage.setItem('kb_tts_enabled', String(val));
  };

  /** Play the TTS file for a message. Stops any currently playing audio first. */
  const playTts = useCallback((tts_path, msgIdx) => {
    if (!tts_path) return;
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.onended = null;
      audioRef.current.onerror = null;
    }
    const audio = new Audio(`/api/get_tts?path=${encodeURIComponent(tts_path)}`);
    audioRef.current = audio;
    setPlayingIdx(msgIdx);
    audio.play().catch(() => {
      // Autoplay policy blocked it – silently ignore
      setPlayingIdx(null);
    });
    audio.onended = () => setPlayingIdx(null);
    audio.onerror = () => setPlayingIdx(null);
  }, []);

  /** Called after every API response with a tts_path */
  const maybeAutoPlay = useCallback(
    (tts_path, msgIdx) => {
      if (ttsEnabled && tts_path) {
        playTts(tts_path, msgIdx);
      }
    },
    [ttsEnabled, playTts]
  );

  // Restore the most recent exchanges once, so a returning farmer continues
  // where they left off instead of seeing an empty chat. The fetch promise is
  // shared across StrictMode's double effect run and applied exactly once.
  const historyPromiseRef = useRef(null);
  const historyAppliedRef = useRef(false);
  useEffect(() => {
    if (!historyPromiseRef.current) historyPromiseRef.current = getConversations();
    historyPromiseRef.current
      .then((rows) => {
        if (historyAppliedRef.current) return;
        historyAppliedRef.current = true;
        const recent = (rows || []).slice(0, 6).reverse();
        const restored = [];
        for (const conv of recent) {
          const ts = conv.created_at ? Date.parse(conv.created_at) : Date.now();
          if (conv.transcript) restored.push({ role: 'user', content: conv.transcript, ts });
          const reply = conv.metadata?.reply_text;
          if (reply) restored.push({ role: 'assistant', content: reply, ts, tts_path: conv.tts_path ?? null });
        }
        if (restored.length) {
          setMessages((m) => [...m, ...restored]);
        }
      })
      .catch(() => { /* history is optional; a fresh chat still works */ });
  }, []);

  // Track connectivity for the offline state.
  useEffect(() => {
    const goOnline = () => setOffline(false);
    const goOffline = () => setOffline(true);
    window.addEventListener('online', goOnline);
    window.addEventListener('offline', goOffline);
    return () => {
      window.removeEventListener('online', goOnline);
      window.removeEventListener('offline', goOffline);
    };
  }, []);

  // Cleanup audio on unmount
  useEffect(() => {
    return () => {
      if (audioRef.current) {
        audioRef.current.pause();
      }
    };
  }, []);

  // ── Banner handlers ─────────────────────────
  const handleBannerEnable = () => {
    persistTts(true);
    setShowBanner(false);
  };
  const handleBannerDismiss = () => {
    persistTts(false);
    setShowBanner(false);
  };

  // ── Chat handlers ───────────────────────────

  const scrollToBottom = useCallback(
    () => bottomRef.current?.scrollIntoView({ behavior: 'smooth' }),
    []
  );

  /* Auto-scroll whenever messages change */
  useEffect(() => {
    const raf = requestAnimationFrame(scrollToBottom);
    return () => cancelAnimationFrame(raf);
  }, [messages, scrollToBottom]);

  /* ── Streaming text send ───────────────────────────────────────────────── */
  const sendText = async (override) => {
    const text = (override ?? input).trim();
    if (!text || loading) return;
    // Offline guard — never fire a request with no connection.
    if (offline) return;

    setInput('');
    setLoading(true);

    // Reset provenance for this new turn — the panel reflects the latest answer.
    setSources([]);
    setToolsUsed([]);

    /* 1. Push user bubble */
    setMessages((m) => [...m, { role: 'user', content: text, ts: Date.now() }]);

    /* 2. Push an empty streaming assistant bubble */
    setMessages((m) => [
      ...m,
      { role: 'assistant', content: '', ts: Date.now(), streaming: true, citations: [], tools: [] },
    ]);

    try {
      await streamChat(
        text,
        lat,
        lon,
        /* onChunk — backend sends incremental pieces; append to grow the
           cumulative reply. (api.js forwards each piece via onChunk.) */
        (chunk) => {
          setMessages((m) => {
            const copy = [...m];
            const last = copy[copy.length - 1];
            if (last?.streaming) {
              copy[copy.length - 1] = { ...last, content: last.content + chunk };
            }
            return copy;
          });
        },
        /* onDone */
        (fullText, tts_path, payload) => {
          setMessages((m) => {
            const copy = [...m];
            const last = copy[copy.length - 1];
            if (last?.streaming) {
              copy[copy.length - 1] = {
                ...last,
                content: fullText,
                streaming: false,
                tts_path: tts_path ?? null,
                evidence_quality: payload?.evidence_quality ?? null,
                confidence: payload?.confidence ?? null,
              };
            }
            return copy;
          });
          setLoading(false);
          if (tts_path) {
            setTimeout(() => maybeAutoPlay(tts_path, messages.length + 1), 50);
          }
        },
        /* onError */
        (errMsg) => {
          setMessages((m) => {
            const copy = [...m];
            const last = copy[copy.length - 1];
            if (last?.streaming) {
              copy[copy.length - 1] = {
                ...last,
                content: errMsg,
                streaming: false,
                error: true,
              };
            } else {
              copy.push({
                role: 'assistant',
                content: errMsg,
                ts: Date.now(),
                error: true,
              });
            }
            return copy;
          });
          setLoading(false);
        },
        /* onCitation — a retrieved knowledge source; record it (never fake it) */
        (c) => {
          setMessages((m) => {
            const copy = [...m];
            const last = copy[copy.length - 1];
            if (last?.streaming) {
              copy[copy.length - 1] = {
                ...last,
                citations: [...(last.citations || []), c],
              };
            }
            return copy;
          });
          setSources((prev) => [
            ...prev,
            { title: c.title, detail: c.snippet, url: c.url, score: c.score, trust_level: c.trust_level, authority: c.authority },
          ]);
        },
        /* onTool — a farm tool the orchestrator invoked; record it (never fake it) */
        (t) => {
          setMessages((m) => {
            const copy = [...m];
            const last = copy[copy.length - 1];
            if (last?.streaming) {
              copy[copy.length - 1] = {
                ...last,
                tools: [...(last.tools || []), t],
              };
            }
            return copy;
          });
          setToolsUsed((prev) => [
            ...prev,
            { name: t.name, called: t.called, summary: t.summary, provenance: t.provenance, error: t.error },
          ]);
        },
      );
    } catch (err) {
      /* Catch unexpected rejections */
      setMessages((m) => {
        const copy = [...m];
        const last = copy[copy.length - 1];
        if (last?.streaming) {
          copy[copy.length - 1] = {
            ...last,
            content: err.message,
            streaming: false,
            error: true,
          };
        }
        return copy;
      });
      setLoading(false);
    }
  };

  /* ── Farmer feedback ──────────────────────────────────────────────────────
     Sends exactly what the farmer saw (question, answer, cited sources) so a
     curator can reproduce the problem. Never blocks the conversation. */
  const submitFeedback = async (index, rating, reason, comment) => {
    const answerMsg = messages[index];
    const queryMsg = messages[index - 1];
    if (!answerMsg || !queryMsg || queryMsg.role !== 'user') return;
    setFeedback((f) => ({ ...f, [index]: 'sending' }));
    setFeedbackError('');
    try {
      await postFeedback({
        query: queryMsg.content,
        answer: answerMsg.content,
        rating,
        reason: reason || undefined,
        comment: comment?.trim() || undefined,
        sources: (answerMsg.citations || []).map((c) => ({ chunk_id: c.id, title: c.title, score: c.score })),
      });
      setFeedback((f) => ({ ...f, [index]: 'sent' }));
      setFeedbackDraft(null);
    } catch (err) {
      setFeedback((f) => ({ ...f, [index]: undefined }));
      setFeedbackError(err.message);
    }
  };

  /* ── Voice recording (unchanged) ──────────────────────────────────────── */
  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (e) => chunksRef.current.push(e.data);
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunksRef.current, { type: 'audio/webm' });
        const file = new File([blob], 'voice.webm', { type: 'audio/webm' });
        setMessages((m) => [...m, { role: 'user', content: 'Voice message', ts: Date.now() }]);
        setLoading(true);
        try {
          const res = await postUploadAudio(file, lat, lon);
          setMessages((m) => {
            const updated = [
              ...m,
              { role: 'assistant', content: res.reply_text, ts: Date.now(), tts_path: res.tts_path ?? null, evidence_quality: res.evidence_quality ?? null, vision_quality: res.vision_quality ?? null, confidence: res.confidence ?? null },
            ];
            setTimeout(() => maybeAutoPlay(res.tts_path, updated.length - 1), 50);
            return updated;
          });
        } catch (err) {
          setMessages((m) => [
            ...m,
            { role: 'assistant', content: err.message, ts: Date.now(), error: true },
          ]);
        } finally {
          setLoading(false);
        }
      };
      recorder.start();
      mediaRecorderRef.current = recorder;
      setRecording(true);
    } catch {
      setMicError('Microphone access was denied. Allow the microphone in your browser settings to use voice input.');
    }
  };

  const stopRecording = () => {
    mediaRecorderRef.current?.stop();
    setRecording(false);
  };

  /* ── Image upload (unchanged) ─────────────────────────────────────────── */
  const handleImageUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setMessages((m) => [...m, { role: 'user', content: 'Image uploaded', ts: Date.now() }]);
    setLoading(true);
    try {
      const res = await postUploadImage(file, lat, lon, '');
      setMessages((m) => {
        const updated = [
          ...m,
          { role: 'assistant', content: res.reply_text, ts: Date.now(), tts_path: res.tts_path ?? null, evidence_quality: res.evidence_quality ?? null, vision_quality: res.vision_quality ?? null, confidence: res.confidence ?? null },
        ];
        setTimeout(() => maybeAutoPlay(res.tts_path, updated.length - 1), 50);
        return updated;
      });
    } catch (err) {
      setMessages((m) => [
        ...m,
        { role: 'assistant', content: err.message, ts: Date.now(), error: true },
      ]);
    } finally {
      setLoading(false);
    }
  };

  /* ── Render ───────────────────────────────────────────────────────────── */
  const isEmptyState = messages.length === 1 && messages[0].role === 'assistant';

  return (
    <div className="flex flex-col h-[calc(100vh-8rem)]">
      {/* ── TTS Onboarding Banner ── */}
      {showBanner && (
        <TtsBanner onEnable={handleBannerEnable} onDismiss={handleBannerDismiss} />
      )}

      <div className="flex flex-1 min-h-0 gap-3">
        {/* ── Main chat column ── */}
        <div className="flex flex-col flex-1 min-w-0">
          {/* ── Top controls bar with TTS toggle + context panel toggle ── */}
          <div className="flex items-center justify-end gap-2 pb-2">
            <button
              onClick={() => setShowSources((v) => !v)}
              className={`tts-toggle ${showSources ? 'tts-toggle--on' : 'tts-toggle--off'}`}
              title="Toggle context panel"
              aria-label="Toggle context panel"
              aria-pressed={showSources}
            >
              <Bot size={16} />
            </button>
            <button
              id="tts-toggle"
              onClick={() => persistTts(!ttsEnabled)}
              className={`tts-toggle ${ttsEnabled ? 'tts-toggle--on' : 'tts-toggle--off'}`}
              title={ttsEnabled ? 'Mute voice replies' : 'Enable voice replies'}
              aria-label={ttsEnabled ? 'Mute voice replies' : 'Enable voice replies'}
              aria-pressed={ttsEnabled}
            >
              {ttsEnabled ? <Volume2 size={16} /> : <VolumeX size={16} />}
            </button>
          </div>

          {/* ── Offline note ── */}
          {offline && (
            <div
              className="mb-3 flex items-center gap-2 rounded-btn border border-warning/25 bg-warning-light px-4 py-2.5 text-caption text-warning-dark"
              role="alert"
            >
              <Alert size={16} aria-hidden="true" />
              <span>
                You appear to be offline. Replies need a connection — your
                message will be ready to send once you&apos;re back online.
              </span>
            </div>
          )}

          {/* ── Messages ── */}
          <div className="flex-1 overflow-y-auto space-y-3 pb-4 -mx-4 px-4">
            {messages.map((msg, i) => (
              <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div
                      className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed relative
                    ${msg.role === 'user'
                      ? 'bg-primary text-white rounded-br-md'
                      : msg.error
                        ? 'bg-danger-light text-danger rounded-bl-md'
                        : 'bg-surface shadow-card text-text-primary rounded-bl-md'
                    }`}
                >
                      {/* Bot label + sound-wave indicator */}
                      {msg.role === 'assistant' && (
                        <span className="mb-1 flex items-center gap-1.5 text-xs text-text-secondary">
                          <Bot size={14} aria-hidden="true" /> {t('app.name')}
                          {playingIdx === i && <SoundWave />}
                        </span>
                      )}

                      <div className={`prose prose-sm max-w-none text-sm leading-relaxed${msg.streaming ? ' kb-streaming-cursor' : ''}`}>
                        <ReactMarkdown
                          components={{
                            h2: ({children}) => <h2 className="font-semibold text-sm mt-3 mb-1">{children}</h2>,
                            h3: ({children}) => <h3 className="font-medium text-sm mt-2 mb-1">{children}</h3>,
                            ul: ({children}) => <ul className="list-disc list-inside space-y-1 my-2">{children}</ul>,
                            li: ({children}) => <li className="text-sm">{children}</li>,
                            strong: ({children}) => <strong className="font-semibold">{children}</strong>,
                            p: ({children}) => <p className="mb-2 last:mb-0">{children}</p>,
                          }}
                        >
                          {msg.content}
                        </ReactMarkdown>
                      </div>

                      {/* Inline provenance: citations + tools streamed for THIS answer */}
                      {msg.role === 'assistant' && msg.citations?.length > 0 && (
                        <div className="mt-2 flex flex-wrap gap-1.5">
                          {msg.citations.map((c, ci) => (
                            <a
                              key={ci}
                              href={c.url || undefined}
                              target={c.url ? '_blank' : undefined}
                              rel="noreferrer"
                              title={c.snippet}
                              className="inline-flex items-center gap-1 rounded-full border border-border bg-bg px-2.5 py-1 text-xs text-text-secondary transition-colors hover:text-primary"
                            >
                              <ExternalLink size={12} /> {c.title}
                              {c.trust_level && c.trust_level !== 'community' && (
                                <span
                                  className={`rounded-pill px-1.5 py-px text-[10px] font-bold ${c.trust_level === 'official' ? 'bg-success-light text-success-dark' : 'bg-info-light text-info-dark'}`}
                                  title={c.authority ? `Source: ${c.authority}` : 'Source trust level'}
                                >
                                  {c.trust_level}
                                </span>
                              )}
                            </a>
                          ))}
                        </div>
                      )}
                      {/* Evidence-quality badge: weak/none evidence is shown, never hidden */}
                      {msg.role === 'assistant' && msg.evidence_quality && (
                        <div className="mt-2">
                          <span
                            className={`inline-flex items-center rounded-full px-2.5 py-1 text-xs font-medium border ${
                              msg.evidence_quality.level === 'strong'
                                ? 'bg-primary/10 text-primary-dark border-primary/30'
                                : msg.evidence_quality.level === 'moderate'
                                  ? 'bg-info-light text-info-dark border-info'
                                  : 'bg-warning-light text-warning-dark border-warning'
                            }`}
                            title={(msg.evidence_quality.reasons || []).join('; ')}
                          >
                            Evidence: {msg.evidence_quality.level}
                            {msg.evidence_quality.should_abstain ? ' — insufficient evidence' : ''}
                            {typeof msg.confidence === 'number' ? ` · confidence ${Math.round(msg.confidence * 100)}%` : ''}
                          </span>
                        </div>
                      )}
                      {/* Image-quality warning for photo diagnosis (never a confirmed diagnosis) */}
                      {msg.role === 'assistant' && msg.vision_quality && !msg.vision_quality.usable && (
                        <div className="mt-2 rounded-input border border-warning bg-warning-light px-3 py-1.5 text-xs text-warning-dark">
                          Photo quality looks poor ({(msg.vision_quality.issues || []).join(', ') || 'unusable'}).
                          Please retake a sharper, brighter photo in daylight.
                        </div>
                      )}
                      {msg.role === 'assistant' && msg.tools?.length > 0 && (
                        <div className="mt-2">
                          <div className="mb-1 flex items-center gap-1 text-xs text-text-secondary"><Bot size={12} /> Tools used</div>
                          <ul className="flex flex-wrap gap-1.5">
                            {msg.tools.map((tl, ti) => (
                              <li
                                key={ti}
                                title={tl.summary || tl.error || ''}
                                className={`rounded-full px-2.5 py-1 text-xs border ${
                                  tl.called
                                    ? 'bg-primary/10 text-primary border-primary/30'
                                    : 'bg-bg text-text-secondary border-border'
                                }`}
                              >
                                {tl.called ? '✓' : '✕'} {tl.name}
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {/* Per-message replay button for assistant messages */}
                      {msg.role === 'assistant' && !msg.error && msg.tts_path && (
                        <button
                          id={`tts-replay-${i}`}
                          className={`tts-replay-btn ${playingIdx === i ? 'tts-replay-btn--playing' : ''}`}
                          onClick={() => playTts(msg.tts_path, i)}
                          title="Replay audio"
                          aria-label="Replay audio"
                        >
                          {playingIdx === i ? <Pause size={14} /> : <Volume2 size={14} />}
                        </button>
                      )}

                      {/* Was this answer useful? Feeds the knowledge-review queue. */}
                      {msg.role === 'assistant' && !msg.error && !msg.streaming && msg.content && messages[i - 1]?.role === 'user' && (
                        <div className="mt-2 flex items-center gap-1 border-t border-border/60 pt-1.5">
                          {feedback[i] === 'sent' ? (
                            <span className="text-micro text-text-tertiary">Thanks — this helps improve the advice.</span>
                          ) : (
                            <>
                              <button
                                type="button"
                                disabled={feedback[i] === 'sending'}
                                onClick={() => submitFeedback(i, 'up')}
                                className="flex h-8 w-8 items-center justify-center rounded-full text-text-tertiary hover:bg-success-light hover:text-success"
                                aria-label="This answer was helpful"
                                title="Helpful"
                              >
                                <ThumbsUp size={14} />
                              </button>
                              <button
                                type="button"
                                disabled={feedback[i] === 'sending'}
                                onClick={() => setFeedbackDraft({ index: i, reason: 'unclear', comment: '' })}
                                className="flex h-8 w-8 items-center justify-center rounded-full text-text-tertiary hover:bg-danger-light hover:text-danger"
                                aria-label="This answer was not helpful"
                                title="Not helpful"
                              >
                                <ThumbsDown size={14} />
                              </button>
                            </>
                          )}
                        </div>
                      )}

                      {feedbackDraft?.index === i && (
                        <div className="mt-2 rounded-btn border border-border bg-bg p-2">
                          <p className="mb-1 text-micro font-semibold text-text-primary">What was wrong?</p>
                          <div className="mb-1.5 flex flex-wrap gap-1">
                            {FEEDBACK_REASONS.map((r) => (
                              <button
                                key={r.value}
                                type="button"
                                onClick={() => setFeedbackDraft((d) => ({ ...d, reason: r.value }))}
                                className={`rounded-pill border px-2 py-0.5 text-micro font-medium ${feedbackDraft.reason === r.value ? 'border-primary bg-primary text-white' : 'border-border bg-surface text-text-secondary'}`}
                              >
                                {r.label}
                              </button>
                            ))}
                          </div>
                          <textarea
                            rows={2}
                            value={feedbackDraft.comment}
                            onChange={(e) => setFeedbackDraft((d) => ({ ...d, comment: e.target.value }))}
                            placeholder="Optional: what did you expect?"
                            className="mb-1.5 w-full rounded-btn border border-border bg-surface px-2 py-1.5 text-caption"
                          />
                          <div className="flex justify-end gap-1.5">
                            <button type="button" onClick={() => setFeedbackDraft(null)} className="rounded-btn px-2.5 py-1 text-micro font-semibold text-text-secondary hover:bg-primary-50">
                              Cancel
                            </button>
                            <button
                              type="button"
                              onClick={() => submitFeedback(i, 'down', feedbackDraft.reason, feedbackDraft.comment)}
                              className="rounded-btn bg-primary px-2.5 py-1 text-micro font-semibold text-white"
                            >
                              Send feedback
                            </button>
                          </div>
                        </div>
                      )}
                </div>
              </div>
            ))}

            {/* Empty state: starter prompts to help the farmer begin */}
            {isEmptyState && (
              <div className="pt-2">
                <p className="text-sm text-text-secondary mb-2">
                  Try asking something like:
                </p>
                <div className="flex flex-wrap gap-2">
                  {STARTER_PROMPTS.map((p) => (
                    <button
                      key={p}
                      onClick={() => sendText(p)}
                      className="text-left text-xs rounded-full bg-surface shadow-card px-3 py-1.5
                                 text-text-primary hover:bg-primary/10 transition-all"
                    >
                      {p}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Show thinking indicator only while waiting for the first chunk */}
            {loading && messages[messages.length - 1]?.streaming === true && messages[messages.length - 1]?.content === '' && (
              <div className="flex justify-start">
                <div className="bg-surface shadow-card rounded-2xl rounded-bl-md px-4 py-3 flex items-center gap-2">
                  <Spinner size="sm" className="text-primary" />
                  <span className="text-sm text-text-secondary">{t('chat.thinking')}</span>
                </div>
              </div>
            )}

            <div ref={bottomRef} />
          </div>

          {feedbackError && (
            <div className="mb-2 rounded-btn border border-warning/25 bg-warning-light px-3.5 py-2 text-caption text-warning-dark" role="status">
              Feedback could not be sent: {feedbackError}
            </div>
          )}

          {micError && (
            <div className="mb-2 flex items-start justify-between gap-2 rounded-btn border border-danger/25 bg-danger-light px-3.5 py-2.5 text-caption text-danger-dark" role="alert">
              <span>{micError}</span>
              <button type="button" onClick={() => setMicError('')} aria-label="Dismiss" className="rounded-full p-0.5 hover:bg-black/5">
                <X size={14} />
              </button>
            </div>
          )}

          {/* ── Input bar ── */}
          <div className="flex items-center gap-2 pt-3 border-t border-border -mx-4 px-4 bg-bg">
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-full bg-surface text-text-secondary shadow-card transition-colors hover:bg-primary-50 hover:text-primary"
              title={t('chat.attach_image')}
              aria-label={t('chat.attach_image')}
            >
              <Paperclip size={18} />
            </button>
            <input ref={fileInputRef} type="file" accept="image/*" className="hidden" onChange={handleImageUpload} />

            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && sendText()}
              placeholder={t('chat.placeholder')}
              className="input-field flex-1 !py-2.5"
              disabled={loading || offline}
            />

            {input.trim() ? (
              <button
                type="button"
                onClick={sendText}
                disabled={loading || offline}
                className="flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-full bg-primary text-white shadow-card transition-colors hover:bg-primary-700 disabled:opacity-50"
                aria-label={t('chat.send') || 'Send message'}
              >
                <Send size={17} />
              </button>
            ) : (
              <button
                type="button"
                onClick={recording ? stopRecording : startRecording}
                className={`flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-full shadow-card transition-all
                    ${recording ? 'animate-pulse-record bg-danger text-white' : 'bg-surface text-text-secondary hover:bg-primary-50 hover:text-primary'}`}
                title={recording ? t('chat.stop') : t('chat.voice_input')}
                aria-label={recording ? t('chat.stop') : t('chat.voice_input')}
                aria-pressed={recording}
              >
                {recording ? <Square size={15} /> : <Mic size={18} />}
              </button>
            )}
          </div>
        </div>

        {/* ── Context / Sources side panel ── */}
        {showSources && (
          <SourcesPanel
            onClose={() => setShowSources(false)}
            sources={sources}
            tools={toolsUsed}
            lat={lat}
            lon={lon}
            langLabel={getLangLabel()}
          />
        )}
      </div>
    </div>
  );
}
