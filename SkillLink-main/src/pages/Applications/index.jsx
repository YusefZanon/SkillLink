import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Search, Briefcase, Clock, CheckCircle2, XCircle,
  Eye, X, CalendarDays, Building2, Coins, Filter,
  FileText, MessageCircle, Star
} from 'lucide-react';
import { useStore } from '../../context/StoreContext';
import { api } from '../../services/api';
import { APPLICATION_STATUS, JOB_STATUS, formatDate, mapJob } from '../../utils/format';
import './index.css';

const statusOptions = ['All Status', ...Object.values(APPLICATION_STATUS).map((s) => s.label)];

export default function Applications() {
  const navigate = useNavigate();
  const { applications = [], withdrawApplication } = useStore();

  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('All Status');
  const [selectedApplication, setSelectedApplication] = useState(null);
  const [toast, setToast] = useState('');
  const [busy, setBusy] = useState(false);

  const filteredApplications = useMemo(() => {
    let result = [...applications];
    if (search.trim()) {
      const term = search.trim().toLowerCase();
      result = result.filter((application) =>
        [application.jobTitle, application.company, application.status].join(' ').toLowerCase().includes(term));
    }
    if (status !== 'All Status') {
      result = result.filter((application) => application.status === status);
    }
    return result;
  }, [applications, search, status]);

  const countStatus = (key) =>
    key === 'all' ? applications.length : applications.filter((a) => a.statusKey === key).length;

  const showToast = (message) => {
    setToast(message);
    window.clearTimeout(showToast.timer);
    showToast.timer = window.setTimeout(() => setToast(''), 2800);
  };

  const openDetails = async (application) => {
    setSelectedApplication({ ...application, job: null });
    try {
      const job = mapJob(await api.get(`/jobs/${application.jobId}`));
      setSelectedApplication((current) => (current?.id === application.id ? { ...current, job } : current));
    } catch {
      // The job may have been deleted; the application details are still shown.
    }
  };

  const handleWithdraw = async (application) => {
    const confirmed = window.confirm(
      `Withdraw your application for ${application.jobTitle}? Your ${application.tokensSpent} tokens will be refunded.`
    );
    if (!confirmed) return;
    setBusy(true);
    const result = await withdrawApplication(application.id);
    setBusy(false);
    setSelectedApplication(null);
    showToast(result.message);
  };

  const handleMessage = async (application) => {
    setBusy(true);
    try {
      const conversation = application.conversationId
        ? { id: application.conversationId }
        : await api.post('/conversations', { applicationId: application.id });
      navigate(`/messages?c=${conversation.id}`);
    } catch (error) {
      showToast(error.message);
    } finally {
      setBusy(false);
    }
  };

  const getDate = (date) => formatDate(date) || 'Date not available';
  return (
    <div className="applications-page">
      <div className="applications-heading">
        <div>
          <span className="applications-eyebrow">YOUR CAREER JOURNEY</span>
          <h1>My Applications</h1>
          <p>Track your job applications and follow their progress.</p>
        </div>

        <div className="applications-total-badge">
          <FileText size={18} />
          <span>{applications.length} Total Applications</span>
        </div>
      </div>

      <div className="applications-stats">
        <div className="application-stat-card">
          <div className="application-stat-icon total">
            <Briefcase size={20} />
          </div>
          <div>
            <span>Total Applications</span>
            <strong>{countStatus('all')}</strong>
          </div>
        </div>

        <div className="application-stat-card">
          <div className="application-stat-icon pending">
            <Clock size={20} />
          </div>
          <div>
            <span>Under Review</span>
            <strong>{countStatus('under_review')}</strong>
          </div>
        </div>

        <div className="application-stat-card">
          <div className="application-stat-icon review">
            <Star size={20} />
          </div>
          <div>
            <span>Shortlisted</span>
            <strong>{countStatus('shortlisted')}</strong>
          </div>
        </div>

        <div className="application-stat-card">
          <div className="application-stat-icon accepted">
            <CheckCircle2 size={20} />
          </div>
          <div>
            <span>Accepted</span>
            <strong>{countStatus('accepted')}</strong>
          </div>
        </div>
      </div>

      <section className="applications-content">
        <div className="applications-content-heading">
          <div>
            <h2>Application History</h2>
            <p>View and manage all your submitted applications.</p>
          </div>
          <span>{filteredApplications.length} Results</span>
        </div>

        <div className="applications-filters">
          <div className="applications-search">
            <Search size={18} />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by job title or company..."
            />
            {search && (
              <button onClick={() => setSearch('')} aria-label="Clear search">
                <X size={16} />
              </button>
            )}
          </div>

          <label className="applications-status-filter">
            <Filter size={16} />
            <select
              value={status}
              onChange={(e) => setStatus(e.target.value)}
            >
              {statusOptions.map((item) => (
                <option key={item} value={item}>{item}</option>
              ))}
            </select>
          </label>
        </div>

        <div className="applications-list">
          {filteredApplications.map((application) => {
            const className = application.statusClass;

            return (
              <article className="application-card" key={application.id}>
                <div className="application-card-main">
                  <div className="application-company-avatar">
                    {(application.company || 'C').slice(0, 1).toUpperCase()}
                  </div>

                  <div className="application-job-info">
                    <h3>{application.jobTitle}</h3>
                    <p>
                      <Building2 size={14} />
                      {application.company}
                    </p>

                    <div className="application-meta">
                      <span><CalendarDays size={14} /> Applied {getDate(application.appliedAt)}</span>
                      <span><Coins size={14} /> {application.tokensSpent} tokens</span>
                    </div>
                  </div>

                  <div className={`application-status ${className}`}>
                    <span></span>
                    {application.status}
                  </div>
                </div>

                <div className="application-card-footer">
                  <div className="application-budget">
                    <Briefcase size={15} />
                    <span>Job: {JOB_STATUS[application.jobStatus]?.label || application.jobStatus}</span>
                  </div>

                  <div className="application-card-actions">
                    {application.statusKey !== 'withdrawn' && (
                      <button className="application-view-button" onClick={() => handleMessage(application)} disabled={busy}>
                        <MessageCircle size={16} />
                        Message client
                      </button>
                    )}
                    {application.statusKey === 'under_review' && (
                      <button className="application-view-button" onClick={() => handleWithdraw(application)} disabled={busy}>
                        <XCircle size={16} />
                        Withdraw
                      </button>
                    )}
                    <button className="application-view-button" onClick={() => openDetails(application)}>
                      <Eye size={16} />
                      View Details
                    </button>
                  </div>
                </div>
              </article>
            );
          })}

          {filteredApplications.length === 0 && (
            <div className="applications-empty">
              <div><FileText size={28} /></div>
              <h3>No applications found</h3>
              <p>
                {applications.length === 0
                  ? 'You have not applied to any jobs yet. Explore available jobs to get started.'
                  : 'Try changing your search or status filter.'}
              </p>
              <button
                onClick={() => {
                  setSearch('');
                  setStatus('All Status');
                }}
              >
                Clear Filters
              </button>
            </div>
          )}
        </div>
      </section>

      {selectedApplication && (
        <div
          className="application-modal-overlay"
          onClick={() => setSelectedApplication(null)}
        >
          <div
            className="application-modal"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="application-modal-header">
              <div>
                <span className="applications-eyebrow">APPLICATION DETAILS</span>
                <h2>{selectedApplication.jobTitle}</h2>
                <p>{selectedApplication.company}</p>
              </div>

              <button
                onClick={() => setSelectedApplication(null)}
                aria-label="Close"
              >
                <X size={20} />
              </button>
            </div>

            <div className="application-modal-body">
              <div className="application-modal-status">
                <span>Status</span>
                <div className={`application-status ${selectedApplication.statusClass}`}>
                  <span></span>
                  {selectedApplication.status}
                </div>
              </div>

              <div className="application-detail-grid">
                <div>
                  <span>Company</span>
                  <strong>{selectedApplication.company}</strong>
                </div>
                <div>
                  <span>Applied Date</span>
                  <strong>{getDate(selectedApplication.appliedAt)}</strong>
                </div>
                <div>
                  <span>Budget</span>
                  <strong>{selectedApplication.job?.budget || '…'}</strong>
                </div>
                <div>
                  <span>Tokens spent</span>
                  <strong>{selectedApplication.tokensSpent}</strong>
                </div>
              </div>

              {selectedApplication.coverLetter && (
                <>
                  <h3>Your Cover Letter</h3>
                  <p className="application-detail-description">{selectedApplication.coverLetter}</p>
                </>
              )}

              {selectedApplication.job?.description && (
                <>
                  <h3>Project Description</h3>
                  <p className="application-detail-description">
                    {selectedApplication.job.description}
                  </p>
                </>
              )}

              {selectedApplication.job?.skills?.length > 0 && (
                <>
                  <h3>Required Skills</h3>
                  <div className="application-detail-skills">
                    {selectedApplication.job.skills.map((skill) => (
                      <span key={skill}>{skill}</span>
                    ))}
                  </div>
                </>
              )}
            </div>

            <div className="application-modal-footer">
              <button
                className="application-close-button"
                onClick={() => setSelectedApplication(null)}
              >
                Close
              </button>

              {selectedApplication.statusKey === 'under_review' && (
                <button
                  className="application-cancel-button"
                  onClick={() => handleWithdraw(selectedApplication)}
                  disabled={busy}
                >
                  <XCircle size={16} />
                  Withdraw
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {toast && (
        <div className="applications-toast">
          <CheckCircle2 size={18} />
          {toast}
        </div>
      )}
    </div>
  );
}
