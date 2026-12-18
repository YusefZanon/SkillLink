import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { api, getAccessToken, isSessionOver, refreshSession, socketUrl } from '../services/api';
import { showDesktopNotification } from '../utils/desktopNotifications';
import { useAuth } from './AuthContext';

const RealtimeContext = createContext(null);

/** One WebSocket per logged-in client/freelancer, with automatic reconnection. */
export function RealtimeProvider({ children }) {
  const { status, user, forceLogout } = useAuth();
  const listeners = useRef(new Set());
  const socketRef = useRef(null);
  const [connected, setConnected] = useState(false);
  const [presence, setPresence] = useState({});
  const [unreadMessages, setUnreadMessages] = useState(0);

  const enabled = status === 'authenticated' && user && user.role !== 'admin';
  const userId = user?.id;

  const refreshUnread = useCallback(async () => {
    if (!enabled) return;
    try {
      const data = await api.get('/conversations/unread-count');
      setUnreadMessages(data.unread);
    } catch {
      // ignore: the badge is not critical
    }
  }, [enabled]);

  useEffect(() => {
    if (!enabled) return undefined;
    let stopped = false;
    let attempt = 0;
    let retryTimer;
    let pingTimer;

    const connect = () => {
      const socket = new WebSocket(`${socketUrl()}?token=${encodeURIComponent(getAccessToken() || '')}`);
      socketRef.current = socket;

      socket.onmessage = (message) => {
        let event;
        try {
          event = JSON.parse(message.data);
        } catch {
          return;
        }
        if (event.type === 'ready') {
          attempt = 0;
          setConnected(true);
          refreshUnread();
        } else if (event.type === 'presence') {
          setPresence((current) => ({ ...current, [event.userId]: event.online }));
        } else if (event.type === 'message.new' && event.message.senderId !== userId) {
          setUnreadMessages((count) => count + 1);
        } else if (event.type === 'notification.new') {
          showDesktopNotification(event.notification);
        }
        listeners.current.forEach((listener) => listener(event));
      };

      socket.onclose = async (closeEvent) => {
        setConnected(false);
        clearInterval(pingTimer);
        if (stopped) return;
        if (closeEvent.code === 4401) {
          // Token expired or account suspended: try to refresh, otherwise log out.
          try {
            await refreshSession();
          } catch (error) {
            if (isSessionOver(error)) {
              forceLogout();
              return;
            }
            // The server is not answering: keep the login and try again below.
          }
          if (stopped) return;
        }
        const delay = Math.min(1000 * 2 ** attempt, 15000);
        attempt += 1;
        retryTimer = setTimeout(connect, delay);
      };

      pingTimer = setInterval(() => {
        if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ type: 'ping' }));
      }, 25000);
    };

    connect();
    return () => {
      stopped = true;
      clearTimeout(retryTimer);
      clearInterval(pingTimer);
      socketRef.current?.close();
      socketRef.current = null;
      setConnected(false);
    };
  }, [enabled, userId, forceLogout, refreshUnread]);

  const subscribe = useCallback((listener) => {
    listeners.current.add(listener);
    return () => listeners.current.delete(listener);
  }, []);

  const send = useCallback((event) => {
    const socket = socketRef.current;
    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify(event));
      return true;
    }
    return false;
  }, []);

  const value = useMemo(
    () => ({ connected, presence, unreadMessages, refreshUnread, subscribe, send }),
    [connected, presence, unreadMessages, refreshUnread, subscribe, send],
  );
  return <RealtimeContext.Provider value={value}>{children}</RealtimeContext.Provider>;
}

export function useRealtime() {
  const context = useContext(RealtimeContext);
  if (!context) throw new Error('useRealtime must be used inside RealtimeProvider.');
  return context;
}
