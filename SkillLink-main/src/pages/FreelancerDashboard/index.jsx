import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  BriefcaseBusiness,
  Bookmark,
  Coins,
  FileText,
  Search,
  Bell,
  ArrowUpRight,
  Clock3,
  MapPin,
  CheckCircle2,
  X,
  Plus,
  Sparkles,
  TrendingUp,
  Check,
  CircleDollarSign,
} from 'lucide-react';

import { useStore } from '../../context/StoreContext';
import ApplyDialog from '../../components/jobs/ApplyDialog';
import { api } from '../../services/api';
import { usePlatformRules } from '../../services/rules';
import VerifiedBadge from '../../components/VerifiedBadge';
import { mapJob } from '../../utils/format';
import './index.css';

export default function FreelancerDashboard() {
  const navigate = useNavigate();
  const { categories } = usePlatformRules();
  const {
    user,
    applications,
    savedJobs,
    activities,
    notifications,
    unreadNotifications,
    toggleSavedJob,
    markNotificationRead,
    markAllNotificationsRead,
  } = useStore();

  const [jobs, setJobs] = useState([]);
  const [stats, setStats] = useState(null);
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState('All');
  const [selectedJob, setSelectedJob] = useState(null);
  const [applyJob, setApplyJob] = useState(null);
  const [showNotifications, setShowNotifications] = useState(false);
  const [message, setMessage] = useState('');

  const loadDashboard = useCallback(() => api.get('/dashboard/freelancer')
    .then((data) => {
      setJobs(data.recommendedJobs.map(mapJob));
      setStats(data.stats);
    })
    .catch((error) => setMessage(error.message)), []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard, applications.length]);

  const filteredJobs = useMemo(() => {
    return jobs.filter((job) => {
      const searchText = search.toLowerCase();

      const matchesSearch =
        job.title.toLowerCase().includes(searchText) ||
        job.company.toLowerCase().includes(searchText) ||
        job.skills.some((skill) => skill.toLowerCase().includes(searchText));

      const matchesFilter =
        filter === 'All' ||
        job.category === filter;

      return matchesSearch && matchesFilter;
    });
  }, [jobs, search, filter]);

  const profileCompletion = user.profileCompletion || 0;

  function handleApply(jobId) {
    const job = jobs.find((item) => item.id === jobId);
    setSelectedJob(null);
    if (job) setApplyJob(job);
  }

  async function handleSave(jobId) {
    const result = await toggleSavedJob(jobId);
    setMessage(result.message);
  }

  function handleAddTokens() {
    navigate('/tokens');
  }

  return (
    <div className="freelancer-dashboard">
      {message && (
        <div className="dashboard-toast" role="status">
          <CheckCircle2 size={18} />
          <span>{message}</span>
          <button onClick={() => setMessage('')} aria-label="Close message">
            <X size={16} />
          </button>
        </div>
      )}

      <section className="dashboard-welcome">
        <div>
          <span className="dashboard-eyebrow">FREELANCER WORKSPACE</span>
          <h1>Good to see you, {user.fullName.split(' ')[0]}! 👋</h1>
          <p>Here’s what’s happening with your freelance journey today.</p>
        </div>

        <button className="dashboard-primary-btn" onClick={() => {
          document.getElementById('recommended-jobs')?.scrollIntoView({ behavior: 'smooth' });
        }}>
          Find opportunities <ArrowUpRight size={17} />
        </button>
      </section>

      <section className="dashboard-stats">
        <article className="dashboard-stat-card">
          <div className="stat-icon stat-icon-blue"><FileText size={21} /></div>
          <div className="stat-label">Total Applications</div>
          <div className="stat-value">{stats?.totalApplications ?? applications.length}</div>
          <div className="stat-footnote">All submitted applications</div>
        </article>

        <article className="dashboard-stat-card">
          <div className="stat-icon stat-icon-purple"><Bookmark size={21} /></div>
          <div className="stat-label">Saved Jobs</div>
          <div className="stat-value">{savedJobs.length}</div>
          <div className="stat-footnote">Jobs you want to revisit</div>
        </article>

        <article className="dashboard-stat-card">
          <div className="stat-icon stat-icon-orange"><Coins size={21} /></div>
          <div className="stat-label">Available Tokens</div>
          <div className="stat-value">{user.tokens}</div>
          <div className="stat-footnote">Ready to use for applications</div>
          <button className="stat-action" onClick={handleAddTokens}>
            <Plus size={13} /> Get more tokens
          </button>
        </article>

        <article className="dashboard-stat-card">
          <div className="stat-icon stat-icon-green"><TrendingUp size={21} /></div>
          <div className="stat-label">Profile Completion</div>
          <div className="stat-value">{profileCompletion}%</div>
          <div className="stat-progress">
            <span style={{ width: `${profileCompletion}%` }} />
          </div>
          <div className="stat-footnote">Keep improving your profile</div>
        </article>
      </section>

      <section className="dashboard-main-grid">
        <div className="dashboard-primary-column">
          <section className="dashboard-panel" id="recommended-jobs">
            <div className="dashboard-panel-heading">
              <div>
                <span className="dashboard-eyebrow">MATCHED TO YOUR SKILLS</span>
                <h2>Recommended Jobs</h2>
                <p>Opportunities picked for your professional skills.</p>
              </div>
              <span className="dashboard-count">{filteredJobs.length} jobs</span>
            </div>

            <div className="job-search-row">
              <div className="job-search-input">
                <Search size={18} />
                <input
                  type="search"
                  placeholder="Search jobs, companies or skills..."
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                />
                {search && (
                  <button onClick={() => setSearch('')} aria-label="Clear search">
                    <X size={15} />
                  </button>
                )}
              </div>

              <select
                value={filter}
                onChange={(event) => setFilter(event.target.value)}
                aria-label="Filter jobs by category"
              >
                <option value="All">All categories</option>
                {categories.map((category) => (
                  <option key={category} value={category}>{category}</option>
                ))}
              </select>
            </div>

            <div className="recommended-jobs-list">
              {filteredJobs.length === 0 ? (
                <div className="dashboard-empty">
                  <Search size={28} />
                  <strong>No matching jobs found</strong>
                  <span>Try another keyword or category.</span>
                  <button onClick={() => { setSearch(''); setFilter('All'); }}>
                    Clear filters
                  </button>
                </div>
              ) : (
                filteredJobs.map((job) => {
                  const isSaved = savedJobs.includes(job.id);
                  const isApplied = job.applied || applications.some((item) => item.jobId === job.id);

                  return (
                    <article className="recommended-job-card" key={job.id}>
                      <div className="job-company-logo">{job.logo}</div>

                      <div className="job-card-content">
                        <div className="job-card-topline">
                          <div>
                            <h3>{job.title}</h3>
                            <span className="job-company-name">{job.company} <VerifiedBadge show={job.clientVerified} /></span>
                          </div>

                          <button
                            className={`job-save-btn ${isSaved ? 'saved' : ''}`}
                            onClick={() => handleSave(job.id)}
                            aria-label={isSaved ? 'Remove saved job' : 'Save job'}
                            title={isSaved ? 'Remove saved job' : 'Save job'}
                          >
                            <Bookmark size={19} fill={isSaved ? 'currentColor' : 'none'} />
                          </button>
                        </div>

                        <div className="job-meta">
                          <span><MapPin size={14} /> {job.type}</span>
                          <span><CircleDollarSign size={14} /> {job.budget}</span>
                          <span><Clock3 size={14} /> {job.postedAt}</span>
                        </div>

                        <div className="job-skills">
                          {job.skills.map((skill) => (
                            <span key={skill}>{skill}</span>
                          ))}
                        </div>

                        <div className="job-card-footer">
                          <span className="job-token-cost">
                            <Coins size={15} /> {job.tokensRequired} tokens to apply
                          </span>

                          <div className="job-card-actions">
                            <button
                              className="job-details-btn"
                              onClick={() => setSelectedJob(job)}
                            >
                              View details
                            </button>

                            <button
                              className="job-apply-btn"
                              disabled={isApplied}
                              onClick={() => handleApply(job.id)}
                            >
                              {isApplied ? <><Check size={15} /> Applied</> : 'Apply now'}
                            </button>
                          </div>
                        </div>
                      </div>
                    </article>
                  );
                })
              )}
            </div>
          </section>

          <section className="dashboard-panel">
            <div className="dashboard-panel-heading">
              <div>
                <span className="dashboard-eyebrow">YOUR PROGRESS</span>
                <h2>Recent Activity</h2>
              </div>
            </div>

            <div className="activity-list">
              {activities.slice(0, 5).map((activity) => (
                <div className="activity-item" key={activity.id}>
                  <div className={`activity-dot activity-${activity.type}`} />
                  <div className="activity-description">
                    <strong>{activity.title}</strong>
                    <p>{activity.description}</p>
                    <span>{activity.date}</span>
                  </div>
                </div>
              ))}

              {activities.length === 0 && (
                <p className="dashboard-muted">Your activity will appear here.</p>
              )}
            </div>
          </section>
        </div>

        <aside className="dashboard-side-column">
          <section className="dashboard-profile-card">
            <div className="profile-card-top">
              <div className="dashboard-avatar">{user.avatar}</div>
              <span className="profile-online-dot" />
            </div>

            <h3>{user.fullName}</h3>
            <p>{user.title}</p>

            <div className="profile-completion-heading">
              <span>Profile strength</span>
              <strong>{profileCompletion}%</strong>
            </div>

            <div className="profile-progress-track">
              <span style={{ width: `${profileCompletion}%` }} />
            </div>

            <button
              className="profile-edit-btn"
              onClick={() => navigate('/profile')}
            >
              Complete your profile <ArrowUpRight size={15} />
            </button>
          </section>

          <section className="dashboard-panel token-panel">
            <div className="side-panel-heading">
              <div className="side-panel-icon"><Coins size={19} /></div>
              <div>
                <h3>Token Wallet</h3>
                <span>Your application credits</span>
              </div>
            </div>

            <div className="wallet-balance">
              <strong>{user.tokens}</strong>
              <span>Available tokens</span>
            </div>

            <button className="wallet-add-btn" onClick={handleAddTokens}>
              <Plus size={16} /> Open the Token Store
            </button>

            <p className="demo-disclaimer">Token purchases are a demo: no real payment is processed.</p>
          </section>

          <section className="dashboard-panel notification-panel">
            <div className="side-panel-heading">
              <div className="side-panel-icon notification-side-icon"><Bell size={19} /></div>
              <div>
                <h3>Notifications</h3>
                <span>{unreadNotifications} unread</span>
              </div>
            </div>

            <button
              className="notification-toggle"
              onClick={() => setShowNotifications(!showNotifications)}
            >
              {showNotifications ? 'Hide notifications' : 'View notifications'}
              <ArrowUpRight size={15} />
            </button>

            {showNotifications && (
              <div className="dashboard-notifications">
                {notifications.map((notification) => (
                  <button
                    className={`dashboard-notification ${notification.read ? 'read' : ''}`}
                    key={notification.id}
                    onClick={() => markNotificationRead(notification.id)}
                  >
                    <span className="notification-status" />
                    <span>
                      <strong>{notification.title}</strong>
                      <small>{notification.message}</small>
                      <small>{notification.date}</small>
                    </span>
                  </button>
                ))}

                {notifications.length === 0 && (
                  <p className="dashboard-muted">No notifications yet.</p>
                )}

                {unreadNotifications > 0 && (
                  <button
                    className="mark-all-read"
                    onClick={markAllNotificationsRead}
                  >
                    Mark all as read
                  </button>
                )}
              </div>
            )}
          </section>

          <section className="dashboard-ai-card">
            <div className="ai-card-icon"><Sparkles size={21} /></div>
            <h3>Meet your AI Assistant</h3>
            <p>Ask how tokens, applications, messaging and everything else on SkillLink work, in English or Arabic.</p>
            <button onClick={() => navigate('/ai-assistant')}>
              Explore AI Assistant <ArrowUpRight size={15} />
            </button>
          </section>
        </aside>
      </section>

      {applyJob && (
        <ApplyDialog job={applyJob} onClose={() => setApplyJob(null)} onDone={setMessage} />
      )}

      {selectedJob && (
        <div className="job-modal-backdrop" onClick={() => setSelectedJob(null)}>
          <section
            className="job-details-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="job-modal-title"
            onClick={(event) => event.stopPropagation()}
          >
            <button
              className="job-modal-close"
              onClick={() => setSelectedJob(null)}
              aria-label="Close job details"
            >
              <X size={20} />
            </button>

            <span className="dashboard-eyebrow">JOB DETAILS</span>
            <h2 id="job-modal-title">{selectedJob.title}</h2>
            <p className="modal-company">{selectedJob.company} · {selectedJob.type}</p>

            <div className="modal-job-info">
              <span><CircleDollarSign size={16} /> {selectedJob.budget}</span>
              <span><BriefcaseBusiness size={16} /> {selectedJob.experience}</span>
              <span><FileText size={16} /> {selectedJob.applicants} applicants</span>
            </div>

            <h3>About this project</h3>
            <p className="modal-job-description">{selectedJob.description}</p>

            <h3>Required skills</h3>
            <div className="job-skills modal-skills">
              {selectedJob.skills.map((skill) => <span key={skill}>{skill}</span>)}
            </div>

            <div className="modal-apply-footer">
              <span><Coins size={16} /> {selectedJob.tokensRequired} tokens</span>
              <button
                className="job-apply-btn"
                disabled={selectedJob.applied || applications.some((item) => item.jobId === selectedJob.id)}
                onClick={() => handleApply(selectedJob.id)}
              >
                {selectedJob.applied || applications.some((item) => item.jobId === selectedJob.id)
                  ? 'Already applied'
                  : 'Apply for this job'}
              </button>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
