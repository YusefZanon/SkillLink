import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft, Users, MapPin, DollarSign, CalendarDays, Star, CheckCircle2,
  XCircle, MessageCircle, Eye, X, Coins, BriefcaseBusiness
} from 'lucide-react';
import { useRealtime } from '../../context/RealtimeContext';
import { api } from '../../services/api';
import VerifiedBadge from '../../components/VerifiedBadge';
import { APPLICATION_STATUS, JOB_STATUS, formatDate, mapJob } from '../../utils/format';
import './index.css';

const FILTERS = ['all', 'under_review', 'shortlisted', 'accepted', 'rejected', 'cancelled'];

function rate(value) {
  if (value == null || value === '') return null;
  return `$${Number(value).toLocaleString()}/hr`;
}

export default function Applicants() {
  const { jobId } = useParams();
  const navigate = useNavigate();
  const { subscribe } = useRealtime();

  const [job, setJob] = useState(null);
  const [applicants, setApplicants] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [filter, setFilter] = useState('all');
  const [profile, setProfile] = useState(null);
  const [busyId, setBusyId] = useState(null);
  const [toast, setToast] = useState('');

  const load = useCallback(() => Promise.all([
    api.get(`/jobs/${jobId}`),
    api.get(`/jobs/${jobId}/applications`),
  ])
    .then(([jobData, list]) => {
      setJob(mapJob(jobData));
      setApplicants(list);
      setError('');
    })
    .catch((err) => setError(err.message))
    .finally(() => setLoading(false)), [jobId]);

  useEffect(() => {
    load();
  }, [load]);

  // New applications and withdrawals arrive as notifications.
  useEffect(() => subscribe((event) => {
    if (event.type === 'notification.new') load();
  }), [subscribe, load]);

  const counts = useMemo(() => {
    const result = { all: applicants.length };
    applicants.forEach((a) => { result[a.status] = (result[a.status] || 0) + 1; });
    return result;
  }, [applicants]);

  const visible = filter === 'all' ? applicants : applicants.filter((a) => a.status === filter);

  const showToast = (message) => {
    setToast(message);
    window.clearTimeout(showToast.timer);
    showToast.timer = window.setTimeout(() => setToast(''), 2800);
  };

  const changeStatus = async (applicant, status) => {
    const name = applicant.freelancer.fullName;
    const questions = {
      accepted: `Accept ${name} for this project? The project moves to In Progress, and all other waiting applicants are cancelled without a refund.`,
      rejected: `Reject ${name}'s application? This cannot be undone and the tokens are not refunded.`,
    };
    if (questions[status] && !window.confirm(questions[status])) return;
    setBusyId(applicant.id);
    try {
      await api.patch(`/applications/${applicant.id}/status`, { status });
      showToast(`${name} was ${APPLICATION_STATUS[status].label.toLowerCase()}.`);
      await load();
    } catch (err) {
      showToast(err.message);
    } finally {
      setBusyId(null);
    }
  };

  const message = async (applicant) => {
    setBusyId(applicant.id);
    try {
      const conversation = applicant.conversationId
        ? { id: applicant.conversationId }
        : await api.post('/conversations', { applicationId: applicant.id });
      navigate(`/messages?c=${conversation.id}`);
    } catch (err) {
      showToast(err.message);
      setBusyId(null);
    }
  };

  const canShortlist = (a) => a.status === 'under_review';
  const canAccept = (a) => ['under_review', 'shortlisted'].includes(a.status) && job?.status === 'open';
  const canReject = (a) => ['under_review', 'shortlisted'].includes(a.status);

  if (loading) {
    return <div className="applicants-page"><p><span className="inline-spinner" /> Loading applicants…</p></div>;
  }

  if (error && !job) {
    return (
      <div className="applicants-page">
        <Link to="/client-dashboard" className="applicants-back"><ArrowLeft size={16} /> Back to Dashboard</Link>
        <div className="page-error">{error}</div>
      </div>
    );
  }

  const jobStatus = JOB_STATUS[job.status] || { label: job.status, className: 'open' };

  return (
    <div className="applicants-page">
      <Link to="/client-dashboard" className="applicants-back"><ArrowLeft size={16} /> Back to Dashboard</Link>

      <header className="applicants-job">
        <div className="applicants-job-icon"><BriefcaseBusiness size={22} /></div>
        <div className="applicants-job-info">
          <span className={`applicants-job-status ${jobStatus.className}`}>{jobStatus.label}</span>
          <h1>{job.title}</h1>
          <p>
            {job.category} · {job.type} · {job.budget}
            {job.deadline ? ` · Deadline ${formatDate(job.deadline)}` : ''}
          </p>
        </div>
        <div className="applicants-job-count">
          <Users size={18} />
          <strong>{applicants.length}</strong>
          <span>applicant{applicants.length === 1 ? '' : 's'}</span>
        </div>
      </header>

      {job.status !== 'open' && (
        <p className="applicants-note">
          {job.status === 'pending'
            ? 'This project is waiting for approval. You can accept a freelancer once it is open again.'
            : `This project is ${jobStatus.label.toLowerCase()}, so no more applicants can be accepted.`}
        </p>
      )}

      <div className="applicants-filters" role="tablist">
        {FILTERS.map((key) => (
          <button
            key={key}
            role="tab"
            aria-selected={filter === key}
            className={filter === key ? 'active' : ''}
            onClick={() => setFilter(key)}
          >
            {key === 'all' ? 'All' : APPLICATION_STATUS[key].label}
            <span>{counts[key] || 0}</span>
          </button>
        ))}
      </div>

      {visible.length === 0 ? (
        <div className="applicants-empty">
          <Users size={30} />
          <h3>{applicants.length ? 'No applicants with this status' : 'No applicants yet'}</h3>
          <p>
            {applicants.length
              ? 'Choose another filter to see the other applicants.'
              : 'You will receive a notification as soon as a freelancer applies.'}
          </p>
        </div>
      ) : (
        <div className="applicants-list">
          {visible.map((applicant) => {
            const f = applicant.freelancer;
            const status = APPLICATION_STATUS[applicant.status];
            const busy = busyId === applicant.id;
            return (
              <article className="applicant-card" key={applicant.id}>
                <div className="applicant-top">
                  <div className="applicant-avatar">{f.avatar}</div>
                  <div className="applicant-identity">
                    <h3>{f.fullName} <VerifiedBadge show={f.isVerified} /></h3>
                    <p>{f.title || 'Freelancer'}</p>
                    <div className="applicant-facts">
                      {f.location && <span><MapPin size={13} /> {f.location}</span>}
                      {rate(f.hourlyRate) && <span><DollarSign size={13} /> {rate(f.hourlyRate)}</span>}
                      <span><CalendarDays size={13} /> Applied {formatDate(applicant.createdAt)}</span>
                      <span><Coins size={13} /> {applicant.tokensSpent} tokens</span>
                    </div>
                  </div>
                  <span className={`applicant-status ${status.className}`}>{status.label}</span>
                </div>

                {f.skills.length > 0 && (
                  <div className="applicant-skills">
                    {f.skills.slice(0, 8).map((skill) => <span key={skill}>{skill}</span>)}
                  </div>
                )}

                <div className="applicant-cover">
                  <strong>Cover letter</strong>
                  <p dir="auto">{applicant.coverLetter || 'No cover letter was included.'}</p>
                </div>

                <div className="applicant-actions">
                  <button type="button" className="ghost" onClick={() => setProfile(applicant)}>
                    <Eye size={15} /> View profile
                  </button>
                  <button type="button" className="ghost" onClick={() => message(applicant)} disabled={busy}>
                    <MessageCircle size={15} /> Message
                  </button>
                  {canShortlist(applicant) && (
                    <button type="button" className="shortlist" onClick={() => changeStatus(applicant, 'shortlisted')} disabled={busy}>
                      <Star size={15} /> Shortlist
                    </button>
                  )}
                  {canAccept(applicant) && (
                    <button type="button" className="accept" onClick={() => changeStatus(applicant, 'accepted')} disabled={busy}>
                      <CheckCircle2 size={15} /> Accept
                    </button>
                  )}
                  {canReject(applicant) && (
                    <button type="button" className="reject" onClick={() => changeStatus(applicant, 'rejected')} disabled={busy}>
                      <XCircle size={15} /> Reject
                    </button>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      )}

      {profile && (
        <div className="applicants-modal-overlay" onClick={() => setProfile(null)}>
          <div className="applicants-modal" role="dialog" aria-modal="true" onClick={(e) => e.stopPropagation()}>
            <button className="applicants-modal-close" onClick={() => setProfile(null)} aria-label="Close"><X size={20} /></button>
            <div className="applicant-top">
              <div className="applicant-avatar large">{profile.freelancer.avatar}</div>
              <div className="applicant-identity">
                <h3>{profile.freelancer.fullName} <VerifiedBadge show={profile.freelancer.isVerified} /></h3>
                <p>{profile.freelancer.title || 'Freelancer'}</p>
                <div className="applicant-facts">
                  {profile.freelancer.location && <span><MapPin size={13} /> {profile.freelancer.location}</span>}
                  {rate(profile.freelancer.hourlyRate) && <span><DollarSign size={13} /> {rate(profile.freelancer.hourlyRate)}</span>}
                  <span><CalendarDays size={13} /> Member since {formatDate(profile.freelancer.memberSince)}</span>
                </div>
              </div>
            </div>
            <h4>About</h4>
            <p className="applicants-modal-bio" dir="auto">{profile.freelancer.bio || 'This freelancer has not written a bio yet.'}</p>
            <h4>Skills</h4>
            {profile.freelancer.skills.length ? (
              <div className="applicant-skills">
                {profile.freelancer.skills.map((skill) => <span key={skill}>{skill}</span>)}
              </div>
            ) : <p className="applicants-modal-bio">No skills listed.</p>}
            <h4>Cover letter for this project</h4>
            <p className="applicants-modal-bio" dir="auto">{profile.coverLetter || 'No cover letter was included.'}</p>
          </div>
        </div>
      )}

      {toast && <div className="applicants-toast">{toast}</div>}
    </div>
  );
}
