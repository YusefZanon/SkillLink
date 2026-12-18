import { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, ChevronLeft, ChevronRight, X, XCircle } from 'lucide-react';
import { api } from '../../services/api';
import VerifiedBadge from '../../components/VerifiedBadge';
import { JOB_STATUS, formatDate, mapJob } from '../../utils/format';
import './admin.css';

const PAGE_SIZE = 20;

export default function AdminJobs() {
  const [status, setStatus] = useState('pending');
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ items: [], total: 0, loaded: false, error: '' });
  const [reloadKey, setReloadKey] = useState(0);
  const [busyId, setBusyId] = useState(null);
  const [rejecting, setRejecting] = useState(null);
  const [reason, setReason] = useState('');
  const [toast, setToast] = useState('');

  useEffect(() => {
    let cancelled = false;
    api.get('/admin/jobs', { status, page, pageSize: PAGE_SIZE })
      .then((result) => {
        if (!cancelled) setData({ items: result.items.map(mapJob), total: result.total, loaded: true, error: '' });
      })
      .catch((error) => {
        if (!cancelled) setData((current) => ({ ...current, loaded: true, error: error.message }));
      });
    return () => { cancelled = true; };
  }, [status, page, reloadKey]);

  const showToast = (message) => {
    setToast(message);
    window.clearTimeout(showToast.timer);
    showToast.timer = window.setTimeout(() => setToast(''), 2800);
  };

  const closeDialog = useCallback(() => {
    setRejecting(null);
    setReason('');
  }, []);

  const review = async (job, action, body) => {
    setBusyId(job.id);
    try {
      await api.post(`/admin/jobs/${job.id}/${action}`, body);
      showToast(action === 'approve' ? `"${job.title}" is now open.` : `"${job.title}" was not approved.`);
      closeDialog();
      // The last job of a page is gone: go back one page.
      if (data.items.length === 1 && page > 1) setPage(page - 1);
      else setReloadKey((key) => key + 1);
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
          <h1>Project Approval</h1>
          <p>New and reworded projects stay hidden from freelancers until you approve them.</p>
        </div>
        <select
          className="admin-status-select"
          value={status}
          onChange={(e) => { setStatus(e.target.value); setPage(1); }}
          aria-label="Filter by status"
        >
          {Object.entries(JOB_STATUS).map(([key, { label }]) => <option key={key} value={key}>{label}</option>)}
        </select>
      </div>

      {data.error && <div className="page-error">{data.error}</div>}
      {!data.loaded && <p><span className="inline-spinner" /> Loading…</p>}
      {data.loaded && !data.error && data.items.length === 0 && (
        <div className="admin-card admin-muted">
          {status === 'pending' ? 'Nothing is waiting for approval.' : 'No projects have this status.'}
        </div>
      )}

      {data.items.map((job) => (
        <article className="admin-card admin-job" key={job.id}>
          <div className="admin-job-head">
            <div>
              <h2>{job.title}</h2>
              <p>{job.company} <VerifiedBadge show={job.clientVerified} /> · sent {job.postedAt.toLowerCase()}</p>
            </div>
            {job.status === 'pending' && (
              <div className="admin-job-actions">
                <button className="admin-button" onClick={() => review(job, 'approve')} disabled={busyId === job.id}>
                  <CheckCircle2 size={16} /> Approve
                </button>
                <button className="admin-button danger" onClick={() => setRejecting(job)} disabled={busyId === job.id}>
                  <XCircle size={16} /> Do not approve
                </button>
              </div>
            )}
          </div>
          <p className="admin-job-facts">
            {job.category} · {job.type} · {job.budget} · {job.experience}
            {job.deadline && ` · Deadline ${formatDate(job.deadline)}`}
            {job.applicants > 0 && ` · ${job.applicants} applicants`}
          </p>
          <p className="admin-job-text" dir="auto">{job.description}</p>
          {job.skills.length > 0 && <p className="admin-muted">Skills: {job.skills.join(', ')}</p>}
          {job.reviewNote && <p className="review-note" dir="auto"><strong>Reason given:</strong> {job.reviewNote}</p>}
        </article>
      ))}

      {data.total > PAGE_SIZE && (
        <div className="admin-pagination">
          <span>{data.total} projects</span>
          <div>
            <button onClick={() => setPage(page - 1)} disabled={page <= 1} aria-label="Previous page"><ChevronLeft size={16} /></button>
            <span>Page {page} of {pages}</span>
            <button onClick={() => setPage(page + 1)} disabled={page >= pages} aria-label="Next page"><ChevronRight size={16} /></button>
          </div>
        </div>
      )}

      {rejecting && (
        <div className="admin-modal-overlay" onClick={closeDialog}>
          <form
            className="admin-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="reject-title"
            onClick={(e) => e.stopPropagation()}
            onSubmit={(e) => {
              e.preventDefault();
              review(rejecting, 'reject', { reason: reason.trim() });
            }}
          >
            <div className="admin-modal-head">
              <h2 id="reject-title">Do not approve this project</h2>
              <button type="button" onClick={closeDialog} aria-label="Close"><X size={18} /></button>
            </div>
            <label>
              Reason (the client sees this)
              <textarea
                rows={4}
                required
                minLength={5}
                maxLength={500}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="For example: please explain what the freelancer should deliver."
                dir="auto"
              />
            </label>
            <div className="admin-modal-actions">
              <button type="button" className="admin-button secondary" onClick={closeDialog}>Cancel</button>
              <button type="submit" className="admin-button danger" disabled={reason.trim().length < 5 || busyId === rejecting.id}>
                Send to client
              </button>
            </div>
          </form>
        </div>
      )}

      {toast && <div className="admin-toast">{toast}</div>}
    </div>
  );
}
