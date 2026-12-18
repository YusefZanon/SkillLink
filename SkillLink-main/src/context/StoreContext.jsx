import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api } from '../services/api';
import { mapApplication, mapJob, timeAgo } from '../utils/format';
import { useAuth } from './AuthContext';
import { useRealtime } from './RealtimeContext';

const StoreContext = createContext(null);

function mapNotification(n) {
  return { ...n, read: n.isRead, date: timeAgo(n.createdAt) };
}

function mapActivity(a) {
  return { ...a, date: timeAgo(a.createdAt) };
}

/** Shared account data for the logged-in user, loaded from the API. */
export function StoreProvider({ children }) {
  const { user, status, reloadUser } = useAuth();
  const { subscribe } = useRealtime();
  const role = user?.role;

  const [notifications, setNotifications] = useState([]);
  const [unreadNotifications, setUnreadNotifications] = useState(0);
  const [activities, setActivities] = useState([]);
  const [applications, setApplications] = useState([]);
  const [savedJobList, setSavedJobList] = useState([]);
  const [transactions, setTransactions] = useState([]);

  // Loaders return promises and only set state once the response has arrived.
  const loadNotifications = useCallback(() => api.get('/notifications').then((data) => {
    setNotifications(data.items.map(mapNotification));
    setUnreadNotifications(data.unreadCount);
  }), []);

  const loadActivities = useCallback(() => api.get('/activities').then((data) => {
    setActivities(data.map(mapActivity));
  }), []);

  const loadApplications = useCallback(() => api.get('/applications/mine').then((data) => {
    setApplications(data.map(mapApplication));
  }), []);

  const loadSavedJobs = useCallback(() => api.get('/saved-jobs').then((data) => {
    setSavedJobList(data.map(mapJob));
  }), []);

  const loadTransactions = useCallback(() => api.get('/tokens/transactions', { pageSize: 100 }).then((data) => {
    setTransactions(data.items);
  }), []);

  const refreshAll = useCallback(() => {
    if (status !== 'authenticated' || role === 'admin') return Promise.resolve();
    const tasks = [loadNotifications(), loadActivities(), loadTransactions()];
    if (role === 'freelancer') tasks.push(loadApplications(), loadSavedJobs());
    return Promise.allSettled(tasks);
  }, [status, role, loadNotifications, loadActivities, loadApplications, loadSavedJobs, loadTransactions]);

  // The provider is remounted per user (see AppProviders), so there is no stale data to reset.
  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  // Live updates: a new notification usually means balances or statuses changed too.
  useEffect(() => subscribe((event) => {
    if (event.type !== 'notification.new') return;
    const tasks = [loadNotifications(), loadActivities(), loadTransactions(), reloadUser()];
    if (role === 'freelancer') tasks.push(loadApplications());
    Promise.allSettled(tasks);
  }), [subscribe, role, loadNotifications, loadActivities, loadApplications, loadTransactions, reloadUser]);

  const savedJobs = useMemo(() => savedJobList.map((job) => job.id), [savedJobList]);

  const applyToJob = useCallback(async (jobId, coverLetter = '') => {
    try {
      await api.post(`/jobs/${jobId}/apply`, { coverLetter });
      await Promise.allSettled([reloadUser(), loadApplications(), loadTransactions(), loadActivities(),
        loadNotifications()]);
      return { success: true, message: 'Your application was submitted successfully!' };
    } catch (error) {
      return { success: false, message: error.message };
    }
  }, [reloadUser, loadApplications, loadTransactions, loadActivities, loadNotifications]);

  const toggleSavedJob = useCallback(async (jobId) => {
    const isSaved = savedJobs.includes(jobId);
    try {
      if (isSaved) await api.delete(`/saved-jobs/${jobId}`);
      else await api.post(`/saved-jobs/${jobId}`);
      await Promise.allSettled([loadSavedJobs(), loadActivities()]);
      return { success: true, saved: !isSaved,
        message: isSaved ? 'Job removed from saved jobs.' : 'Job saved successfully.' };
    } catch (error) {
      return { success: false, saved: isSaved, message: error.message };
    }
  }, [savedJobs, loadSavedJobs, loadActivities]);

  const withdrawApplication = useCallback(async (applicationId) => {
    try {
      await api.post(`/applications/${applicationId}/withdraw`);
      await Promise.allSettled([reloadUser(), loadApplications(), loadTransactions(), loadActivities()]);
      return { success: true, message: 'Application withdrawn. Your tokens were refunded.' };
    } catch (error) {
      return { success: false, message: error.message };
    }
  }, [reloadUser, loadApplications, loadTransactions, loadActivities]);

  const purchaseTokens = useCallback(async (packageId) => {
    try {
      const result = await api.post('/tokens/purchase', { packageId });
      await Promise.allSettled([reloadUser(), loadTransactions(), loadActivities(), loadNotifications()]);
      return { success: true, message: result.message };
    } catch (error) {
      return { success: false, message: error.message };
    }
  }, [reloadUser, loadTransactions, loadActivities, loadNotifications]);

  /** After the AI Assistant charged for an answer. */
  const refreshTokens = useCallback(
    () => Promise.allSettled([reloadUser(), loadTransactions()]),
    [reloadUser, loadTransactions],
  );

  const updateProfile = useCallback(async (data) => {
    try {
      await api.put('/users/me/profile', data);
      await Promise.allSettled([reloadUser(), loadActivities()]);
      return { success: true, message: 'Profile updated successfully.' };
    } catch (error) {
      return { success: false, message: error.message };
    }
  }, [reloadUser, loadActivities]);

  const markNotificationRead = useCallback(async (id) => {
    const data = await api.post(`/notifications/${id}/read`);
    setNotifications(data.items.map(mapNotification));
    setUnreadNotifications(data.unreadCount);
  }, []);

  const markAllNotificationsRead = useCallback(async () => {
    const data = await api.post('/notifications/read-all');
    setNotifications(data.items.map(mapNotification));
    setUnreadNotifications(data.unreadCount);
  }, []);

  const value = {
    user,
    notifications,
    unreadNotifications,
    activities,
    applications,
    savedJobs,
    savedJobList,
    tokenTransactions: transactions,
    applyToJob,
    toggleSavedJob,
    withdrawApplication,
    purchaseTokens,
    refreshTokens,
    updateProfile,
    markNotificationRead,
    markAllNotificationsRead,
    refreshAll,
    loadApplications,
    loadActivities,
  };

  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>;
}

export function useStore() {
  const context = useContext(StoreContext);
  if (!context) throw new Error('useStore must be used inside StoreProvider.');
  return context;
}
