import { useEffect, useState } from 'react';
import { CheckCircle2, Search, ShieldCheck, ShieldOff, ChevronLeft, ChevronRight } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { api } from '../../services/api';
import VerifiedBadge from '../../components/VerifiedBadge';
import { formatDate, initials, timeAgo } from '../../utils/format';
import './admin.css';

const PAGE_SIZE = 20;

export default function AdminUsers() {
  const { user: me } = useAuth();
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState('');
  const [role, setRole] = useState('');
  const [state, setState] = useState('');
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ items: [], total: 0, loaded: false, error: '' });
  const [busyId, setBusyId] = useState(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [toast, setToast] = useState('');

  // Debounce the search box.
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setQuery(search.trim());
      setPage(1);
    }, 300);
    return () => window.clearTimeout(timer);
  }, [search]);

  useEffect(() => {
    let cancelled = false;
    const params = { page, pageSize: PAGE_SIZE };
    if (query) params.q = query;
    if (role) params.role = role;
    if (state === 'verified' || state === 'unverified') params.isVerified = state === 'verified';
    else if (state) params.isActive = state === 'active';
    api.get('/admin/users', params)
      .then((result) => {
        if (!cancelled) setData({ items: result.items, total: result.total, loaded: true, error: '' });
      })
      .catch((error) => {
        if (!cancelled) setData((current) => ({ ...current, loaded: true, error: error.message }));
      });
    return () => { cancelled = true; };
  }, [query, role, state, page, reloadKey]);

  const showToast = (message) => {
    setToast(message);
    window.clearTimeout(showToast.timer);
    showToast.timer = window.setTimeout(() => setToast(''), 2800);
  };

  const toggleActive = async (target) => {
    const suspend = target.isActive;
    const question = suspend
      ? `Suspend ${target.fullName}? They will be logged out immediately and cannot log in, send messages or use the AI assistant.`
      : `Reactivate ${target.fullName}?`;
    if (!window.confirm(question)) return;
    setBusyId(target.id);
    try {
      await api.patch(`/admin/users/${target.id}`, { isActive: !suspend });
      showToast(suspend ? `${target.fullName} was suspended.` : `${target.fullName} was reactivated.`);
      setReloadKey((key) => key + 1);
    } catch (error) {
      showToast(error.message);
    } finally {
      setBusyId(null);
    }
  };

  const toggleVerified = async (target) => {
    if (target.isVerified && !window.confirm(`Remove the Verified badge from ${target.fullName}?`)) return;
    setBusyId(target.id);
    try {
      await api.patch(`/admin/users/${target.id}`, { isVerified: !target.isVerified });
      showToast(target.isVerified ? `${target.fullName} is no longer verified.` : `${target.fullName} is now verified.`);
      setReloadKey((key) => key + 1);
    } catch (error) {
      showToast(error.message);
    } finally {
      setBusyId(null);
    }
  };

  const pages = Math.max(1, Math.ceil(data.total / PAGE_SIZE));

  return (
    <div className="admin-page">
      <div className="admin-heading">
        <div>
          <span className="admin-eyebrow">ADMINISTRATION</span>
          <h1>Users</h1>
          <p>Verify accounts you have checked, and suspend users who break the platform rules.</p>
        </div>
      </div>

      <div className="admin-toolbar">
        <div className="admin-search">
          <Search size={17} />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by name or email..."
            aria-label="Search users"
          />
        </div>
        <select value={role} onChange={(e) => { setRole(e.target.value); setPage(1); }} aria-label="Filter by role">
          <option value="">All roles</option>
          <option value="freelancer">Freelancers</option>
          <option value="client">Clients</option>
          <option value="admin">Admins</option>
        </select>
        <select value={state} onChange={(e) => { setState(e.target.value); setPage(1); }} aria-label="Filter by status">
          <option value="">All statuses</option>
          <option value="active">Active</option>
          <option value="suspended">Suspended</option>
          <option value="verified">Verified</option>
          <option value="unverified">Not verified</option>
        </select>
      </div>

      {data.error && <div className="page-error">{data.error}</div>}

      <div className="admin-card admin-table-card">
        <table className="admin-table">
          <thead>
            <tr>
              <th>User</th>
              <th>Role</th>
              <th>Tokens</th>
              <th>Joined</th>
              <th>Last seen</th>
              <th>Status</th>
              <th aria-label="Actions" />
            </tr>
          </thead>
          <tbody>
            {!data.loaded && (
              <tr><td colSpan={7}><span className="inline-spinner" /> Loading…</td></tr>
            )}
            {data.loaded && data.items.length === 0 && (
              <tr><td colSpan={7} className="admin-muted">No users match these filters.</td></tr>
            )}
            {data.items.map((u) => (
              <tr key={u.id}>
                <td>
                  <div className="admin-user-cell">
                    <div className="admin-avatar">{initials(u.fullName)}</div>
                    <div>
                      <strong>{u.fullName} <VerifiedBadge show={u.isVerified} /></strong>
                      <span>{u.email}</span>
                    </div>
                  </div>
                </td>
                <td><span className={`admin-role ${u.role}`}>{u.role}</span></td>
                <td>{u.role === 'admin' ? '—' : u.tokenBalance}</td>
                <td>{formatDate(u.createdAt)}</td>
                <td>{u.lastSeenAt ? timeAgo(u.lastSeenAt) : '—'}</td>
                <td>
                  <span className={`admin-pill ${u.isActive ? 'ok' : 'bad'}`}>
                    {u.isActive ? 'Active' : 'Suspended'}
                  </span>
                </td>
                <td className="admin-actions-cell">
                  {u.role !== 'admin' && (
                    <button
                      className="admin-button small secondary"
                      onClick={() => toggleVerified(u)}
                      disabled={busyId === u.id}
                    >
                      <CheckCircle2 size={14} /> {u.isVerified ? 'Remove badge' : 'Verify'}
                    </button>
                  )}{' '}
                  {u.id !== me?.id && (
                    <button
                      className={`admin-button small ${u.isActive ? 'danger' : 'secondary'}`}
                      onClick={() => toggleActive(u)}
                      disabled={busyId === u.id}
                    >
                      {u.isActive ? <><ShieldOff size={14} /> Suspend</> : <><ShieldCheck size={14} /> Reactivate</>}
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="admin-pagination">
        <span>{data.total} user{data.total === 1 ? '' : 's'}</span>
        <div>
          <button onClick={() => setPage((p) => p - 1)} disabled={page <= 1} aria-label="Previous page">
            <ChevronLeft size={16} />
          </button>
          <span>Page {page} of {pages}</span>
          <button onClick={() => setPage((p) => p + 1)} disabled={page >= pages} aria-label="Next page">
            <ChevronRight size={16} />
          </button>
        </div>
      </div>

      {toast && <div className="admin-toast">{toast}</div>}
    </div>
  );
}
