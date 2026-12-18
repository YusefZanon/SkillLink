import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Users, BriefcaseBusiness, FileText, MessageCircle, Bot, BookOpen,
  ShieldOff, RefreshCw, CheckCircle2, AlertTriangle
} from 'lucide-react';
import { api } from '../../services/api';
import { APPLICATION_STATUS, JOB_STATUS } from '../../utils/format';
import './admin.css';

const sum = (obj = {}) => Object.values(obj).reduce((a, b) => a + b, 0);

function Breakdown({ data = {}, labels }) {
  const entries = Object.keys(labels).map((key) => [key, data[key] || 0]);
  return (
    <ul className="admin-breakdown">
      {entries.map(([key, value]) => (
        <li key={key}><span>{labels[key].label || labels[key]}</span><strong>{value}</strong></li>
      ))}
    </ul>
  );
}

function StatusPill({ ok, okText = 'OK', badText = 'Unavailable' }) {
  return (
    <span className={`admin-pill ${ok ? 'ok' : 'bad'}`}>
      {ok ? <CheckCircle2 size={13} /> : <AlertTriangle size={13} />} {ok ? okText : badText}
    </span>
  );
}

export default function AdminOverview() {
  const [stats, setStats] = useState(null);
  const [health, setHealth] = useState(null);
  const [error, setError] = useState('');
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(() => Promise.allSettled([
    api.get('/admin/stats'),
    api.get('/health'),
  ]).then(([statsResult, healthResult]) => {
    if (statsResult.status === 'fulfilled') {
      setStats(statsResult.value);
      setError('');
    } else {
      setError(statsResult.reason.message);
    }
    setHealth(healthResult.status === 'fulfilled' ? healthResult.value : { db: 'error', ollama: 'error', models: {} });
  }), []);

  useEffect(() => {
    load();
  }, [load]);

  const refresh = async () => {
    setRefreshing(true);
    await load();
    setRefreshing(false);
  };

  return (
    <div className="admin-page">
      <div className="admin-heading">
        <div>
          <span className="admin-eyebrow">ADMINISTRATION</span>
          <h1>Overview</h1>
          <p>Platform activity and the health of the AI assistant.</p>
        </div>
        <button className="admin-button secondary" onClick={refresh} disabled={refreshing}>
          <RefreshCw size={16} className={refreshing ? 'spin' : ''} /> Refresh
        </button>
      </div>

      {error && <div className="page-error">{error}</div>}
      {!stats && !error && <p><span className="inline-spinner" /> Loading…</p>}

      {stats && (
        <>
          <div className="admin-stats-grid">
            <div className="admin-stat">
              <div className="admin-stat-icon purple"><Users size={20} /></div>
              <span>Users</span>
              <strong>{sum(stats.users)}</strong>
              <small>{stats.users.freelancer || 0} freelancers · {stats.users.client || 0} clients</small>
            </div>
            <div className="admin-stat">
              <div className="admin-stat-icon red"><ShieldOff size={20} /></div>
              <span>Suspended</span>
              <strong>{stats.suspendedUsers}</strong>
              <small><Link to="/admin/users">Manage users</Link></small>
            </div>
            <div className="admin-stat">
              <div className="admin-stat-icon blue"><BriefcaseBusiness size={20} /></div>
              <span>Jobs</span>
              <strong>{sum(stats.jobs)}</strong>
              <small>
                {stats.jobs.open || 0} open · <Link to="/admin/jobs">{stats.jobs.pending || 0} waiting for approval</Link>
              </small>
            </div>
            <div className="admin-stat">
              <div className="admin-stat-icon orange"><FileText size={20} /></div>
              <span>Applications</span>
              <strong>{sum(stats.applications)}</strong>
              <small>{stats.applications.accepted || 0} accepted</small>
            </div>
            <div className="admin-stat">
              <div className="admin-stat-icon green"><MessageCircle size={20} /></div>
              <span>Messages</span>
              <strong>{stats.messages}</strong>
              <small>Between clients and freelancers</small>
            </div>
            <div className="admin-stat">
              <div className="admin-stat-icon purple"><Bot size={20} /></div>
              <span>Assistant questions</span>
              <strong>{stats.assistantQuestions}</strong>
              <small>All time</small>
            </div>
          </div>

          <div className="admin-columns">
            <section className="admin-card">
              <h2>Jobs by status</h2>
              <Breakdown data={stats.jobs} labels={JOB_STATUS} />
            </section>
            <section className="admin-card">
              <h2>Applications by status</h2>
              <Breakdown data={stats.applications} labels={APPLICATION_STATUS} />
            </section>
            <section className="admin-card">
              <h2><BookOpen size={17} /> AI assistant</h2>
              <ul className="admin-breakdown">
                <li><span>Database</span><StatusPill ok={health?.db === 'ok'} /></li>
                <li><span>Ollama</span><StatusPill ok={health?.ollama === 'ok'} /></li>
                {Object.entries(health?.models || {}).map(([model, present]) => (
                  <li key={model}><span>{model}</span><StatusPill ok={present} okText="Installed" badText="Missing" /></li>
                ))}
                <li>
                  <span>Guide pages indexed</span>
                  <strong>{health?.kb?.indexed ?? '–'} / {health?.kb?.documents ?? stats.kbDocuments}</strong>
                </li>
                <li><span>Search chunks</span><strong>{stats.kbChunks}</strong></li>
              </ul>
              <Link className="admin-link" to="/admin/knowledge-base">Open the knowledge base →</Link>
            </section>
          </div>
        </>
      )}
    </div>
  );
}
