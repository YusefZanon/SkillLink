import { Fragment, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Search, Send, Check, CheckCheck, ArrowLeft, MessageCircle, Lock
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useRealtime } from '../../context/RealtimeContext';
import { api } from '../../services/api';
import VerifiedBadge from '../../components/VerifiedBadge';
import { APPLICATION_STATUS, chatDayLabel, formatTime, shortTime, timeAgo } from '../../utils/format';
import './index.css';

const PAGE_SIZE = 50;
const MAX_LENGTH = 4000;
const AVATAR_COLORS = ['blue', 'pink', 'green', 'purple'];

function avatarColor(id = '') {
  let sum = 0;
  for (const char of id) sum += char.charCodeAt(0);
  return AVATAR_COLORS[sum % AVATAR_COLORS.length];
}

function sortConversations(list) {
  return [...list].sort((a, b) =>
    new Date(b.lastMessageAt || b.createdAt) - new Date(a.lastMessageAt || a.createdAt));
}

function addMessages(existing, incoming, { prepend = false } = {}) {
  const ids = new Set(existing.map((m) => m.id));
  const fresh = incoming.filter((m) => !ids.has(m.id));
  if (!fresh.length) return existing;
  return prepend ? [...fresh, ...existing] : [...existing, ...fresh];
}

export default function Messages() {
  const { user } = useAuth();
  const { presence, subscribe, send, refreshUnread } = useRealtime();
  const [searchParams, setSearchParams] = useSearchParams();
  const activeId = searchParams.get('c');

  const [conversations, setConversations] = useState([]);
  const [listLoading, setListLoading] = useState(true);
  const [listError, setListError] = useState('');
  const [threads, setThreads] = useState({});
  const [typing, setTyping] = useState({});
  const [search, setSearch] = useState('');
  const [draft, setDraft] = useState('');
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState('');
  const [mobileChatOpen, setMobileChatOpen] = useState(Boolean(activeId));
  const [visible, setVisible] = useState(() => document.visibilityState === 'visible');

  const messagesRef = useRef(null);
  const keepScrollRef = useRef(null);
  const lastTypingSentRef = useRef(0);
  const conversationsRef = useRef([]);

  const activeConversation = conversations.find((c) => c.id === activeId);
  const thread = activeId ? threads[activeId] : undefined;

  const loadConversations = useCallback(() => api.get('/conversations')
    .then((data) => {
      setConversations(sortConversations(data));
      setListError('');
    })
    .catch((error) => setListError(error.message))
    .finally(() => setListLoading(false)), []);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  useEffect(() => {
    conversationsRef.current = conversations;
  }, [conversations]);

  useEffect(() => {
    const onVisibility = () => setVisible(document.visibilityState === 'visible');
    document.addEventListener('visibilitychange', onVisibility);
    return () => document.removeEventListener('visibilitychange', onVisibility);
  }, []);

  // Load the latest page of the open conversation.
  const hasThread = Boolean(thread);
  useEffect(() => {
    if (!activeId || hasThread) return undefined;
    let cancelled = false;
    api.get(`/conversations/${activeId}/messages`, { limit: PAGE_SIZE })
      .then((items) => {
        if (!cancelled) {
          setThreads((current) => ({
            ...current,
            [activeId]: { items, hasMore: items.length === PAGE_SIZE, error: '' },
          }));
        }
      })
      .catch((error) => {
        if (!cancelled) {
          setThreads((current) => ({ ...current, [activeId]: { items: [], hasMore: false, error: error.message } }));
        }
      });
    return () => { cancelled = true; };
  }, [activeId, hasThread]);

  // Mark the open conversation as read while the page is visible.
  const activeUnread = activeConversation?.unreadCount ?? 0;
  useEffect(() => {
    if (!activeId || !activeUnread || !visible) return;
    api.post(`/conversations/${activeId}/read`)
      .then(() => {
        setConversations((current) => current.map((c) => (c.id === activeId ? { ...c, unreadCount: 0 } : c)));
        refreshUnread();
      })
      .catch(() => {});
  }, [activeId, activeUnread, visible, refreshUnread]);

  // Live events.
  useEffect(() => subscribe((event) => {
    if (event.type === 'ready') {
      // (Re)connected: reload so nothing sent while offline is missed.
      loadConversations();
      setThreads({});
    } else if (event.type === 'message.new') {
      const message = event.message;
      const fromOther = message.senderId !== user.id;
      const known = conversationsRef.current.some((c) => c.id === message.conversationId);
      setConversations((current) => {
        return sortConversations(current.map((c) => (c.id === message.conversationId
          ? {
              ...c,
              lastMessage: message,
              lastMessageAt: message.createdAt,
              unreadCount: fromOther ? c.unreadCount + 1 : c.unreadCount,
            }
          : c)));
      });
      if (!known) loadConversations();
      setThreads((current) => {
        const existing = current[message.conversationId];
        if (!existing) return current;
        return { ...current, [message.conversationId]: { ...existing, items: addMessages(existing.items, [message]) } };
      });
      if (fromOther) {
        setTyping((current) => {
          const next = { ...current };
          delete next[message.conversationId];
          return next;
        });
      }
    } else if (event.type === 'message.read') {
      setConversations((current) => current.map((c) => (c.id === event.conversationId
        ? { ...c, otherLastReadAt: event.readAt }
        : c)));
    } else if (event.type === 'typing') {
      setTyping((current) => {
        const next = { ...current };
        if (event.isTyping) next[event.conversationId] = Date.now();
        else delete next[event.conversationId];
        return next;
      });
      if (event.isTyping) {
        window.setTimeout(() => {
          setTyping((current) => {
            if (!current[event.conversationId] || Date.now() - current[event.conversationId] < 5500) return current;
            const next = { ...current };
            delete next[event.conversationId];
            return next;
          });
        }, 6000);
      }
    } else if (event.type === 'presence' && !event.online) {
      const now = new Date().toISOString();
      setConversations((current) => current.map((c) => (c.otherUser.id === event.userId
        ? { ...c, otherUser: { ...c.otherUser, online: false, lastSeenAt: now } }
        : c)));
    }
  }), [subscribe, user.id, loadConversations]);

  // Keep the view pinned to the newest message, or keep the position when older messages load.
  const items = useMemo(() => thread?.items ?? [], [thread]);
  const lastMessageId = items.length ? items[items.length - 1].id : null;
  useLayoutEffect(() => {
    const box = messagesRef.current;
    if (!box) return;
    if (keepScrollRef.current != null) {
      box.scrollTop = box.scrollHeight - keepScrollRef.current;
      keepScrollRef.current = null;
    } else {
      box.scrollTop = box.scrollHeight;
    }
  }, [lastMessageId, items.length, activeId]);

  const filteredConversations = useMemo(() => {
    const term = search.trim().toLowerCase();
    if (!term) return conversations;
    return conversations.filter((c) =>
      c.otherUser.fullName.toLowerCase().includes(term) || c.jobTitle.toLowerCase().includes(term));
  }, [conversations, search]);

  const totalUnread = conversations.reduce((sum, c) => sum + c.unreadCount, 0);

  const isOnline = (conversation) => presence[conversation.otherUser.id] ?? conversation.otherUser.online;

  const selectConversation = (id) => {
    setSearchParams({ c: id });
    setMobileChatOpen(true);
    setDraft('');
    setSendError('');
  };

  const loadOlder = async () => {
    if (!thread?.items.length) return;
    const box = messagesRef.current;
    try {
      const older = await api.get(`/conversations/${activeId}/messages`, {
        before: thread.items[0].createdAt,
        limit: PAGE_SIZE,
      });
      if (box) keepScrollRef.current = box.scrollHeight - box.scrollTop;
      setThreads((current) => {
        const existing = current[activeId];
        return {
          ...current,
          [activeId]: { ...existing, items: addMessages(existing.items, older, { prepend: true }),
            hasMore: older.length === PAGE_SIZE },
        };
      });
    } catch (error) {
      setSendError(error.message);
    }
  };

  const handleDraftChange = (event) => {
    setDraft(event.target.value);
    // Event timestamps are monotonic, which is all the 3-second throttle needs.
    const now = event.timeStamp;
    if (activeId && event.target.value && now - lastTypingSentRef.current > 3000) {
      lastTypingSentRef.current = now;
      send({ type: 'typing', conversationId: activeId, isTyping: true });
    }
  };

  const stopTyping = () => {
    if (activeId && lastTypingSentRef.current) {
      lastTypingSentRef.current = 0;
      send({ type: 'typing', conversationId: activeId, isTyping: false });
    }
  };

  const sendMessage = async (event) => {
    event.preventDefault();
    const body = draft.trim();
    if (!body || !activeId || sending) return;
    setSending(true);
    setSendError('');
    try {
      const message = await api.post(`/conversations/${activeId}/messages`, { body });
      setDraft('');
      stopTyping();
      setThreads((current) => {
        const existing = current[activeId];
        if (!existing) return current;
        return { ...current, [activeId]: { ...existing, items: addMessages(existing.items, [message]) } };
      });
      setConversations((current) => sortConversations(current.map((c) => (c.id === activeId
        ? { ...c, lastMessage: message, lastMessageAt: message.createdAt }
        : c))));
    } catch (error) {
      setSendError(error.message);
    } finally {
      setSending(false);
    }
  };

  const isRead = (message) => activeConversation?.otherLastReadAt &&
    new Date(activeConversation.otherLastReadAt) >= new Date(message.createdAt);

  const closed = activeConversation?.applicationStatus === 'withdrawn';
  const statusInfo = activeConversation
    ? APPLICATION_STATUS[activeConversation.applicationStatus] || { label: activeConversation.applicationStatus }
    : null;

  const presenceText = (conversation) => {
    if (typing[conversation.id]) return 'typing…';
    if (isOnline(conversation)) return 'Online';
    if (conversation.otherUser.lastSeenAt) return `Last seen ${timeAgo(conversation.otherUser.lastSeenAt).toLowerCase()}`;
    return 'Offline';
  };

  return (
    <section className="messages-page">
      <div className="messages-heading">
        <div>
          <h1>Messages</h1>
          <p>
            {user.role === 'client'
              ? 'Chat with freelancers who applied to your projects.'
              : 'Chat with clients about your applications.'}
          </p>
        </div>
        <div className="messages-total">
          <MessageCircle size={17} />
          {conversations.length} {conversations.length === 1 ? 'Conversation' : 'Conversations'}
        </div>
      </div>

      <div className={`messages-panel ${mobileChatOpen && activeId ? 'chat-open' : ''}`}>
        <aside className="conversations-sidebar">
          <div className="conversations-title">
            <h2>Inbox</h2>
            <span>{totalUnread} unread</span>
          </div>

          <div className="conversation-search">
            <Search size={17} />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search conversations..."
              aria-label="Search conversations"
            />
          </div>

          <div className="conversation-list">
            {listLoading && <div className="empty-conversations"><span className="inline-spinner" /> Loading…</div>}
            {listError && <div className="page-error">{listError}</div>}
            {filteredConversations.map((conversation) => (
              <button
                type="button"
                key={conversation.id}
                className={`conversation-item ${activeId === conversation.id ? 'active' : ''}`}
                onClick={() => selectConversation(conversation.id)}
              >
                <div className={`chat-avatar ${avatarColor(conversation.otherUser.id)}`}>
                  {conversation.otherUser.avatar}
                  {isOnline(conversation) && <span className="online-dot" />}
                </div>
                <div className="conversation-info">
                  <div className="conversation-name-row">
                    <strong>{conversation.otherUser.fullName}</strong>
                    <small>{shortTime(conversation.lastMessage?.createdAt || conversation.createdAt)}</small>
                  </div>
                  <p dir="auto">
                    {typing[conversation.id]
                      ? <em>typing…</em>
                      : conversation.lastMessage
                        ? `${conversation.lastMessage.senderId === user.id ? 'You: ' : ''}${conversation.lastMessage.body}`
                        : 'No messages yet'}
                  </p>
                  <span className="conversation-project">{conversation.jobTitle}</span>
                </div>
                {conversation.unreadCount > 0 && <span className="unread-count">{conversation.unreadCount}</span>}
              </button>
            ))}
            {!listLoading && !listError && filteredConversations.length === 0 && (
              <div className="empty-conversations">
                {conversations.length
                  ? 'No conversations found.'
                  : user.role === 'client'
                    ? 'No conversations yet. Open View Applicants on a project and click Message.'
                    : 'No conversations yet. Open My Applications and click Message client.'}
              </div>
            )}
          </div>
        </aside>

        {activeConversation ? (
          <div className="chat-area">
            <header className="chat-header">
              <button
                type="button"
                className="mobile-back"
                onClick={() => setMobileChatOpen(false)}
                aria-label="Back to conversations"
              >
                <ArrowLeft size={20} />
              </button>
              <div className={`chat-avatar ${avatarColor(activeConversation.otherUser.id)}`}>
                {activeConversation.otherUser.avatar}
                {isOnline(activeConversation) && <span className="online-dot" />}
              </div>
              <div className="chat-header-info">
                <strong>{activeConversation.otherUser.fullName} <VerifiedBadge show={activeConversation.otherUser.isVerified} /></strong>
                <span>
                  {presenceText(activeConversation)}
                  {' · '}
                  {activeConversation.otherUser.role === 'client' ? 'Client' : 'Freelancer'}
                  {activeConversation.otherUser.subtitle ? ` · ${activeConversation.otherUser.subtitle}` : ''}
                </span>
              </div>
            </header>

            <div className="chat-project-banner">
              <div>
                <span>PROJECT DISCUSSION</span>
                <strong>{activeConversation.jobTitle}</strong>
              </div>
              <span className="project-status">Application: {statusInfo.label}</span>
            </div>

            <div className="chat-messages" ref={messagesRef}>
              {!thread && <div className="chat-date-divider"><span>Loading messages…</span></div>}
              {thread?.error && <div className="page-error">{thread.error}</div>}
              {thread?.hasMore && (
                <button type="button" className="load-older" onClick={loadOlder}>Load older messages</button>
              )}
              {thread && !thread.error && items.length === 0 && (
                <div className="chat-date-divider"><span>No messages yet. Say hello!</span></div>
              )}
              {items.map((msg, index) => {
                const mine = msg.senderId === user.id;
                const day = chatDayLabel(msg.createdAt);
                const showDay = index === 0 || chatDayLabel(items[index - 1].createdAt) !== day;
                const read = mine && isRead(msg);
                return (
                  <Fragment key={msg.id}>
                    {showDay && <div className="chat-date-divider"><span>{day}</span></div>}
                    <div className={`message-row ${mine ? 'mine' : 'theirs'}`}>
                      {!mine && (
                        <div className={`message-avatar ${avatarColor(activeConversation.otherUser.id)}`}>
                          {activeConversation.otherUser.avatar}
                        </div>
                      )}
                      <div className="message-content">
                        <div className="message-bubble" dir="auto">{msg.body}</div>
                        <div className="message-meta">
                          {formatTime(msg.createdAt)}
                          {mine && (read
                            ? <CheckCheck size={14} className="read-receipt read" aria-label="Read" />
                            : <Check size={14} className="read-receipt" aria-label="Sent" />)}
                        </div>
                      </div>
                    </div>
                  </Fragment>
                );
              })}
              {typing[activeConversation.id] && (
                <div className="typing-indicator">{activeConversation.otherUser.fullName} is typing…</div>
              )}
            </div>

            {closed ? (
              <div className="chat-closed-note">
                <Lock size={16} /> This application was withdrawn, so the conversation is closed. You can still read the history.
              </div>
            ) : (
              <form className="message-composer" onSubmit={sendMessage}>
                <input
                  value={draft}
                  onChange={handleDraftChange}
                  onBlur={stopTyping}
                  maxLength={MAX_LENGTH}
                  placeholder="Write your message..."
                  aria-label="Write your message"
                  dir="auto"
                />
                <button type="submit" className="send-button" disabled={!draft.trim() || sending}>
                  <Send size={17} />
                  <span>Send</span>
                </button>
              </form>
            )}
            {sendError && <p className="form-error chat-send-error" role="alert">{sendError}</p>}
          </div>
        ) : (
          <div className="no-chat-selected">
            {activeId && !listLoading ? 'Conversation not found.' : 'Select a conversation to start chatting.'}
          </div>
        )}
      </div>
    </section>
  );
}
