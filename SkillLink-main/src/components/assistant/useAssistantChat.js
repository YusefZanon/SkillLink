import { useCallback, useEffect, useRef, useState } from 'react';
import { useStore } from '../../context/StoreContext';
import { api, streamPost } from '../../services/api';

let tempId = 0;
const nextTempId = () => `tmp-${(tempId += 1)}`;

/**
 * Chat state for the AI assistant: streams answers from /assistant/chat (SSE),
 * and opens, lists and deletes saved chats.
 */
export default function useAssistantChat({ withSessions = false } = {}) {
  const { refreshTokens } = useStore();
  const [sessionId, setSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [sending, setSending] = useState(false);
  const [sessions, setSessions] = useState([]);
  const [error, setError] = useState('');
  const abortRef = useRef(null);

  const loadSessions = useCallback(async () => {
    try {
      setSessions(await api.get('/assistant/sessions'));
    } catch {
      // The list is optional; the chat still works.
    }
  }, []);

  useEffect(() => {
    if (withSessions) loadSessions();
  }, [withSessions, loadSessions]);

  // Stop any answer still streaming when the component goes away.
  useEffect(() => () => abortRef.current?.abort(), []);

  const updateMessage = (id, change) => {
    setMessages((current) => current.map((m) => (m.id === id ? { ...m, ...change(m) } : m)));
  };

  const send = useCallback(async (text) => {
    const question = text.trim();
    if (!question || abortRef.current) return;
    const assistantId = nextTempId();
    setError('');
    setMessages((current) => [
      ...current,
      { id: nextTempId(), role: 'user', content: question },
      { id: assistantId, role: 'assistant', content: '', sources: [], streaming: true },
    ]);
    setSending(true);
    const controller = new AbortController();
    abortRef.current = controller;
    let isNewSession = false;

    try {
      await streamPost('/assistant/chat', { message: question, sessionId }, {
        signal: controller.signal,
        onEvent: (event, data) => {
          if (event === 'meta') {
            isNewSession = data.sessionId !== sessionId;
            setSessionId(data.sessionId);
          } else if (event === 'token') {
            updateMessage(assistantId, (m) => ({ content: m.content + data.t }));
          } else if (event === 'error') {
            updateMessage(assistantId, () => ({ content: data.message, failed: true }));
          } else if (event === 'sources') {
            updateMessage(assistantId, () => ({ sources: Array.isArray(data) ? data : [] }));
          } else if (event === 'done') {
            updateMessage(assistantId, () => ({ id: data.messageId, streaming: false }));
            if (data.tokensCharged) refreshTokens();
          }
        },
      });
      updateMessage(assistantId, () => ({ streaming: false }));
    } catch (err) {
      if (err.name === 'AbortError') {
        updateMessage(assistantId, (m) => ({ streaming: false, content: m.content || '(stopped)' }));
        refreshTokens();
      } else {
        updateMessage(assistantId, () => ({ streaming: false, failed: true, content: err.message }));
      }
    } finally {
      abortRef.current = null;
      setSending(false);
      if (isNewSession && withSessions) loadSessions();
    }
  }, [sessionId, withSessions, loadSessions, refreshTokens]);

  const stop = useCallback(() => {
    abortRef.current?.abort();
  }, []);

  const newChat = useCallback(() => {
    abortRef.current?.abort();
    setSessionId(null);
    setMessages([]);
    setError('');
  }, []);

  const openSession = useCallback(async (id) => {
    abortRef.current?.abort();
    try {
      const rows = await api.get(`/assistant/sessions/${id}`);
      setSessionId(id);
      setMessages(rows.map((row) => ({ ...row, sources: row.sources || [] })));
      setError('');
    } catch (err) {
      setError(err.message);
    }
  }, []);

  const deleteSession = useCallback(async (id) => {
    try {
      await api.delete(`/assistant/sessions/${id}`);
      setSessions((current) => current.filter((s) => s.id !== id));
      if (id === sessionId) {
        setSessionId(null);
        setMessages([]);
      }
    } catch (err) {
      setError(err.message);
    }
  }, [sessionId]);

  return {
    sessionId, messages, sending, sessions, error,
    send, stop, newChat, openSession, deleteSession, loadSessions,
  };
}
