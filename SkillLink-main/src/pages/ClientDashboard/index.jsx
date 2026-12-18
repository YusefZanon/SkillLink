import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  BriefcaseBusiness, Users, Wallet, Plus, Search,
  MoreHorizontal, Eye, Edit3, Trash2, Clock,
  CheckCircle2, CircleDot, X, CalendarDays, FileText,
  TrendingUp, Coins, MessageCircle, LifeBuoy, Lock
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useRealtime } from '../../context/RealtimeContext';
import { useStore } from '../../context/StoreContext';
import { api } from '../../services/api';
import { JOB_STATUS, formatDate, mapJob } from '../../utils/format';
import { usePlatformRules } from '../../services/rules';
import JobFormModal from '../../components/jobs/JobFormModal';
import './index.css';

const STATUS_FILTERS = ['All', ...Object.keys(JOB_STATUS)];

const ACTIVITY_ICONS = {
  application: FileText,
  completed: CheckCircle2,
  submitted: Clock,
  published: Plus,
  closed: Lock,
};

export default function ClientDashboard() {
  const navigate = useNavigate();
  const { supportEmail } = usePlatformRules();
  const { user } = useAuth();
  const { subscribe } = useRealtime();
  const { activities = [], loadActivities } = useStore();

  const [projects, setProjects] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState('All');
  const [formJob, setFormJob] = useState(null); // null = closed, {} = new, job = edit
  const [selectedProject, setSelectedProject] = useState(null);
  const [toast, setToast] = useState('');
  const [menuId, setMenuId] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => Promise.all([api.get('/jobs/mine'), api.get('/dashboard/client')])
    .then(([jobs, dashboard]) => {
      setProjects(jobs.map(mapJob));
      setStats(dashboard);
      setError('');
    })
    .catch((err) => setError(err.message))
    .finally(() => setLoading(false)), []);

  useEffect(() => {
    load();
  }, [load]);

  // New applications and withdrawals arrive as notifications.
  useEffect(() => subscribe((event) => {
    if (event.type === 'notification.new') load();
  }), [subscribe, load]);

  // Close the open project menu when clicking anywhere else.
  useEffect(() => {
    if (menuId === null) return undefined;
    const close = () => setMenuId(null);
    window.addEventListener('click', close);
    return () => window.removeEventListener('click', close);
  }, [menuId]);

  const filteredProjects = useMemo(() => {
    const term = search.trim().toLowerCase();
    return projects.filter((project) => {
      const matchesSearch = !term ||
        project.title.toLowerCase().includes(term) ||
        project.category.toLowerCase().includes(term);
      const matchesFilter = filter === 'All' || project.status === filter;
      return matchesSearch && matchesFilter;
    });
  }, [projects, search, filter]);

  const notify = (message) => {
    setToast(message);
    window.clearTimeout(notify.timer);
    notify.timer = window.setTimeout(() => setToast(''), 2800);
  };

  const afterChange = async (message) => {
    notify(message);
    await Promise.allSettled([load(), loadActivities()]);
  };

  const handleSaved = (saved, message) => {
    setFormJob(null);
    if (selectedProject?.id === saved.id) setSelectedProject(mapJob(saved));
    setFilter('All');
    afterChange(message);
  };

  const deleteProject = async (project) => {
    setMenuId(null);
    const question = project.applicants > 0
      ? `"${project.title}" already has applicants, so it will be closed instead of deleted, and pending applicants will be refunded. Continue?`
      : `Delete "${project.title}" permanently?`;
    if (!window.confirm(question)) return;
    setBusy(true);
    try {
      const result = await api.delete(`/jobs/${project.id}`);
      setSelectedProject(null);
      await afterChange(result.message);
    } catch (err) {
      notify(err.message);
    } finally {
      setBusy(false);
    }
  };

  const completeProject = async (project) => {
    setMenuId(null);
    if (!window.confirm(`Mark "${project.title}" as completed?`)) return;
    setBusy(true);
    try {
      const updated = mapJob(await api.post(`/jobs/${project.id}/complete`));
      if (selectedProject?.id === project.id) setSelectedProject(updated);
      await afterChange('Project marked as completed.');
    } catch (err) {
      notify(err.message);
    } finally {
      setBusy(false);
    }
  };

  const viewApplicants = (project) => navigate(`/client/jobs/${project.id}/applicants`);
  // Once a freelancer is accepted, the agreed work can no longer be changed.
  const editable = (project) => ['pending', 'open', 'rejected'].includes(project.status);
  const expired = (project) => project.status === 'open' && !project.acceptsApplications;
  const statusInfo = (status) => JOB_STATUS[status] || { label: status, className: 'open' };
  const firstName = user?.fullName?.split(' ')[0] || '';

  return (
    <section className="client-dashboard">
      <div className="client-welcome">
        <div>
          <span className="client-eyebrow">CLIENT WORKSPACE</span>
          <h1>Welcome back{firstName ? `, ${firstName}` : ''}! 👋</h1>
          <p>Manage your projects and find the right talent for your work.</p>
        </div>
        <button className="client-primary-button" onClick={() => setFormJob({})}>
          <Plus size={18} /> Post a New Project
        </button>
      </div>

      {error && <div className="page-error">{error}</div>}

      <div className="client-stats-grid">
        <div className="client-stat-card">
          <div className="client-stat-icon purple"><BriefcaseBusiness size={21} /></div>
          <div className="client-stat-label">Total Projects</div>
          <div className="client-stat-bottom">
            <strong>{stats?.totalProjects ?? '–'}</strong>
            <span><TrendingUp size={13} /> All time</span>
          </div>
        </div>

        <div className="client-stat-card">
          <div className="client-stat-icon blue"><CircleDot size={21} /></div>
          <div className="client-stat-label">Open Projects</div>
          <div className="client-stat-bottom">
            <strong>{stats?.openProjects ?? '–'}</strong>
            <span>{stats?.waitingProjects ? `${stats.waitingProjects} waiting for approval` : 'Accepting proposals'}</span>
          </div>
        </div>

        <div className="client-stat-card">
          <div className="client-stat-icon orange"><Users size={21} /></div>
          <div className="client-stat-label">Total Proposals</div>
          <div className="client-stat-bottom">
            <strong>{stats?.totalProposals ?? '–'}</strong>
            <span>{stats ? `${stats.pendingProposals} waiting for review` : 'From freelancers'}</span>
          </div>
        </div>

        <div className="client-stat-card">
          <div className="client-stat-icon green"><CheckCircle2 size={21} /></div>
          <div className="client-stat-label">In Progress</div>
          <div className="client-stat-bottom">
            <strong>{stats?.inProgressProjects ?? '–'}</strong>
            <span>Active projects</span>
          </div>
        </div>
      </div>

      <div className="client-dashboard-grid">
        <div className="client-projects-card">
          <div className="client-section-header">
            <div>
              <h2>My Projects</h2>
              <p>Track and manage your posted projects.</p>
            </div>
          </div>

          <div className="client-project-toolbar">
            <div className="client-search">
              <Search size={17} />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search projects..."
                aria-label="Search projects"
              />
            </div>
            <select value={filter} onChange={(e) => setFilter(e.target.value)} aria-label="Filter by status">
              {STATUS_FILTERS.map((value) => (
                <option key={value} value={value}>{value === 'All' ? 'All Status' : statusInfo(value).label}</option>
              ))}
            </select>
          </div>

          <div className="client-project-list">
            {loading && <div className="client-empty"><span className="inline-spinner" /> Loading projects…</div>}

            {filteredProjects.map((project) => (
              <div className="client-project-item" key={project.id}>
                <div className="client-project-main">
                  <div className="client-project-icon">
                    <BriefcaseBusiness size={19} />
                  </div>
                  <div className="client-project-info">
                    <h3>{project.title}</h3>
                    <span>{project.category} · {project.type}</span>
                  </div>
                  <div className="client-project-menu-wrap">
                    <button
                      className="client-more-button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setMenuId(menuId === project.id ? null : project.id);
                      }}
                      aria-label="Project options"
                    >
                      <MoreHorizontal size={19} />
                    </button>
                    {menuId === project.id && (
                      <div className="client-project-menu" onClick={(e) => e.stopPropagation()}>
                        <button onClick={() => { setSelectedProject(project); setMenuId(null); }}>
                          <Eye size={14} /> View details
                        </button>
                        <button onClick={() => { viewApplicants(project); setMenuId(null); }}>
                          <Users size={14} /> View Applicants
                        </button>
                        {editable(project) && (
                          <button onClick={() => { setFormJob(project); setMenuId(null); }}>
                            <Edit3 size={14} /> Edit project
                          </button>
                        )}
                        {project.status === 'in_progress' && (
                          <button onClick={() => completeProject(project)} disabled={busy}>
                            <CheckCircle2 size={14} /> Mark as completed
                          </button>
                        )}
                        {editable(project) && (
                          <button onClick={() => deleteProject(project)} className="delete" disabled={busy}>
                            <Trash2 size={14} /> Delete project
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                </div>

                <div className="client-project-meta">
                  <span className={`client-status ${statusInfo(project.status).className}`}>
                    {statusInfo(project.status).label}
                  </span>
                  <span><Users size={14} /> {project.applicants} Proposals</span>
                  <span><Wallet size={14} /> {project.budget}</span>
                  <span><CalendarDays size={14} /> {project.deadline ? formatDate(project.deadline) : 'No deadline'}</span>
                </div>

                {project.reviewNote && (
                  <p className="review-note" dir="auto"><strong>Why it was not approved:</strong> {project.reviewNote}</p>
                )}
                {expired(project) && (
                  <p className="review-note">The deadline has passed, so freelancers no longer see this project. Set a later deadline to show it again.</p>
                )}

                <div className="client-project-footer">
                  <button onClick={() => viewApplicants(project)}>
                    <Users size={14} /> View Applicants
                  </button>
                  <button onClick={() => setSelectedProject(project)}>
                    <Eye size={14} /> View Project
                  </button>
                </div>
              </div>
            ))}

            {!loading && filteredProjects.length === 0 && (
              <div className="client-empty">
                <BriefcaseBusiness size={30} />
                <strong>{projects.length ? 'No projects found' : 'No projects yet'}</strong>
                <p>
                  {projects.length
                    ? 'Try another search or change the selected status.'
                    : 'Click "Post a New Project" to send your first project for approval.'}
                </p>
              </div>
            )}
          </div>
        </div>

        <aside className="client-side-column">
          <div className="client-activity-card">
            <div className="client-section-header">
              <div>
                <h2>Recent Activity</h2>
                <p>Your latest project updates.</p>
              </div>
            </div>

            <div className="client-activity-list">
              {activities.length === 0 && <p className="client-muted">No activity yet.</p>}
              {activities.slice(0, 6).map((activity) => {
                const Icon = ACTIVITY_ICONS[activity.type] || FileText;
                const className = activity.type === 'application' ? 'proposal' : activity.type;
                return (
                  <div className="client-activity-item" key={activity.id}>
                    <div className={`client-activity-icon ${className}`}>
                      <Icon size={16} />
                    </div>
                    <div>
                      <strong>{activity.title}</strong>
                      <p>{activity.description}</p>
                      <span><Clock size={12} /> {activity.date}</span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="client-talent-card">
            <div className="client-talent-icon"><MessageCircle size={22} /></div>
            <h3>Talk to applicants</h3>
            <p>Open a project's applicants to review profiles, shortlist the best ones and message them directly.</p>
            <button onClick={() => navigate('/messages')}>
              Open Messages
            </button>
          </div>

          <div className="client-help-card">
            <div><LifeBuoy size={18} /><strong>Need help?</strong></div>
            <p>Ask the AI Assistant (chat icon at the bottom right) or contact {supportEmail}.</p>
            <button onClick={() => navigate('/ai-assistant')}>Ask the AI Assistant</button>
          </div>
        </aside>
      </div>

      {formJob && (
        <JobFormModal
          job={formJob.id ? formJob : null}
          onClose={() => setFormJob(null)}
          onSaved={handleSaved}
        />
      )}

      {selectedProject && (
        <div className="client-modal-overlay" onClick={() => setSelectedProject(null)}>
          <div className="client-modal client-details-modal" onClick={(e) => e.stopPropagation()}>
            <div className="client-modal-heading">
              <div>
                <span className={`client-status ${statusInfo(selectedProject.status).className}`}>
                  {statusInfo(selectedProject.status).label}
                </span>
                <h2>{selectedProject.title}</h2>
                <p>{selectedProject.category} · {selectedProject.type} · {selectedProject.experience}</p>
              </div>
              <button onClick={() => setSelectedProject(null)} aria-label="Close modal"><X size={20} /></button>
            </div>
            <div className="client-detail-stats">
              <div><span>Budget</span><strong>{selectedProject.budget}</strong></div>
              <div><span>Proposals</span><strong>{selectedProject.applicants}</strong></div>
              <div><span>Deadline</span><strong>{selectedProject.deadline ? formatDate(selectedProject.deadline) : '—'}</strong></div>
              <div><span>Apply cost</span><strong><Coins size={14} /> {selectedProject.tokensRequired}</strong></div>
            </div>
            <h3>Project Description</h3>
            <p className="client-detail-description">{selectedProject.description}</p>
            {selectedProject.skills?.length > 0 && (
              <>
                <h3>Required Skills</h3>
                <div className="client-skill-tags readonly">
                  {selectedProject.skills.map((skill) => <span key={skill}>{skill}</span>)}
                </div>
              </>
            )}
            <div className="client-modal-actions">
              {selectedProject.status === 'in_progress' && (
                <button className="client-cancel-button" onClick={() => completeProject(selectedProject)} disabled={busy}>
                  <CheckCircle2 size={16} /> Mark as completed
                </button>
              )}
              {editable(selectedProject) && (
                <button className="client-cancel-button" onClick={() => { setFormJob(selectedProject); setSelectedProject(null); }}>
                  <Edit3 size={16} /> Edit project
                </button>
              )}
              <button className="client-primary-button" onClick={() => viewApplicants(selectedProject)}>
                <Users size={16} /> View Applicants
              </button>
            </div>
          </div>
        </div>
      )}

      {toast && <div className="client-toast"><CheckCircle2 size={17} /> {toast}</div>}
    </section>
  );
}
