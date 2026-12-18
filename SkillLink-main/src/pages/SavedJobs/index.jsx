import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Search, Bookmark, BookmarkX, Briefcase, MapPin,
  Clock, Coins, Eye, X, Send, SlidersHorizontal
} from 'lucide-react';
import { useStore } from '../../context/StoreContext';
import ApplyDialog from '../../components/jobs/ApplyDialog';
import VerifiedBadge from '../../components/VerifiedBadge';
import './index.css';

export default function SavedJobs() {
  const navigate = useNavigate();
  const { savedJobList = [], toggleSavedJob } = useStore();

  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('All Categories');
  const [selectedJob, setSelectedJob] = useState(null);
  const [applyJob, setApplyJob] = useState(null);
  const [toast, setToast] = useState('');

  const showToast = (message) => {
    setToast(message);
    window.clearTimeout(showToast.timer);
    showToast.timer = window.setTimeout(() => setToast(''), 2800);
  };

  const categories = useMemo(() => [
    'All Categories',
    ...new Set(savedJobList.map((job) => job.category).filter(Boolean))
  ], [savedJobList]);

  const filteredJobs = savedJobList.filter((job) => {
    const query = search.toLowerCase().trim();
    const matchesSearch =
      !query ||
      job.title?.toLowerCase().includes(query) ||
      job.company?.toLowerCase().includes(query) ||
      job.category?.toLowerCase().includes(query);

    const matchesCategory =
      category === 'All Categories' || job.category === category;

    return matchesSearch && matchesCategory;
  });

  const handleRemove = async (job) => {
    const result = await toggleSavedJob(job.id);
    if (result.success && selectedJob?.id === job.id) setSelectedJob(null);
    showToast(result.message);
  };

  const canApply = (job) => job.acceptsApplications && !job.applied;

  const handleApply = (job) => {
    setSelectedJob(null);
    setApplyJob(job);
  };
  return (
    <div className="saved-jobs-page">
      <div className="saved-page-heading">
        <div>
          <span className="saved-eyebrow">YOUR COLLECTION</span>
          <h1>Saved Jobs</h1>
          <p>Keep track of opportunities you want to come back to.</p>
        </div>
        <div className="saved-count">
          <Bookmark size={19} />
          <span>{savedJobList.length} saved</span>
        </div>
      </div>

      <div className="saved-toolbar">
        <div className="saved-search">
          <Search size={19} />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search saved jobs..."
          />
        </div>

        <div className="saved-category">
          <SlidersHorizontal size={17} />
          <select value={category} onChange={(e) => setCategory(e.target.value)}>
            {categories.map((item) => (
              <option key={item} value={item}>{item}</option>
            ))}
          </select>
        </div>
      </div>

      <div className="saved-results-heading">
        <h2>Your saved opportunities</h2>
        <span>{filteredJobs.length} results</span>
      </div>

      {filteredJobs.length > 0 ? (
        <div className="saved-jobs-grid">
          {filteredJobs.map((job) => (
            <article className="saved-job-card" key={job.id}>
              <div className="saved-card-top">
                <div className="saved-company-icon">
                  <Briefcase size={22} />
                </div>
                <button
                  className="saved-remove-btn"
                  onClick={() => handleRemove(job)}
                  title="Remove from saved jobs"
                  aria-label="Remove saved job"
                >
                  <BookmarkX size={19} />
                </button>
              </div>

              <div className="saved-job-info">
                <span className="saved-job-category">{job.category}</span>
                <h3>{job.title}</h3>
                <p className="saved-company">{job.company} <VerifiedBadge show={job.clientVerified} /></p>
              </div>

              <div className="saved-job-meta">
                <span><MapPin size={15} /> {job.type || 'Not specified'}</span>
                {job.applied && <span className="saved-tag">Applied</span>}
                {!job.acceptsApplications && <span className="saved-tag">Not accepting applications</span>}
                <span><Clock size={15} /> {job.postedAt || 'Recently posted'}</span>
              </div>

              <div className="saved-job-bottom">
                <div>
                  <strong>{job.budget}</strong>
                  <span><Coins size={14} /> {job.tokensRequired} tokens</span>
                </div>
                <button
                  className="saved-view-btn"
                  onClick={() => setSelectedJob(job)}
                >
                  View Details <Eye size={16} />
                </button>
              </div>
            </article>
          ))}
        </div>
      ) : (
        <div className="saved-empty">
          <div className="saved-empty-icon"><Bookmark size={30} /></div>
          <h3>{savedJobList.length ? 'No matching jobs found' : 'No saved jobs yet'}</h3>
          <p>
            {savedJobList.length
              ? 'Try changing your search or category filter.'
              : 'When you find an interesting opportunity, save it and it will appear here.'}
          </p>
          <button onClick={() => navigate('/jobs')}>Explore Jobs</button>
        </div>
      )}

      {selectedJob && (
        <div className="saved-modal-overlay" onClick={() => setSelectedJob(null)}>
          <div className="saved-job-modal" onClick={(e) => e.stopPropagation()}>
            <button className="saved-modal-close" onClick={() => setSelectedJob(null)}>
              <X size={20} />
            </button>
            <span className="saved-job-category">{selectedJob.category}</span>
            <h2>{selectedJob.title}</h2>
            <p className="saved-company">{selectedJob.company}</p>

            <div className="saved-modal-facts">
              <span><MapPin size={16} /> {selectedJob.type}</span>
              <span><Coins size={16} /> {selectedJob.tokensRequired} tokens</span>
              <strong>{selectedJob.budget}</strong>
            </div>

            <h3>Job Description</h3>
            <p className="saved-description">
              {selectedJob.description || 'No description is available for this job yet.'}
            </p>

            {selectedJob.skills?.length > 0 && (
              <>
                <h3>Required Skills</h3>
                <div className="saved-skills">
                  {selectedJob.skills.map((skill) => (
                    <span key={skill}>{skill}</span>
                  ))}
                </div>
              </>
            )}

            <div className="saved-modal-actions">
              <button className="saved-modal-remove" onClick={() => handleRemove(selectedJob)}>
                <BookmarkX size={17} /> Remove
              </button>
              <button
                className="saved-modal-apply"
                onClick={() => handleApply(selectedJob)}
                disabled={!canApply(selectedJob)}
              >
                <Send size={17} /> {selectedJob.applied ? 'Applied' : !selectedJob.acceptsApplications ? 'Not accepting applications' : 'Apply Now'}
              </button>
            </div>
          </div>
        </div>
      )}

      {applyJob && (
        <ApplyDialog job={applyJob} onClose={() => setApplyJob(null)} onDone={showToast} />
      )}

      {toast && <div className="saved-toast">{toast}</div>}
    </div>
  );
}
