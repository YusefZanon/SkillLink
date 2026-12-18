import { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Search, SlidersHorizontal, Clock, Briefcase,
  Bookmark, BookmarkCheck, Coins, X, Send, CheckCircle2,
  ChevronDown, CalendarDays, Users
} from 'lucide-react';
import { useStore } from '../../context/StoreContext';
import ApplyDialog from '../../components/jobs/ApplyDialog';
import VerifiedBadge from '../../components/VerifiedBadge';
import { api } from '../../services/api';
import { usePlatformRules } from '../../services/rules';
import { formatDate, mapJob } from '../../utils/format';
import './index.css';

const PAGE_SIZE = 20;
const jobTypes = ['All Types', 'Remote', 'Hybrid', 'Onsite'];

export default function Jobs() {
  const { user, savedJobs = [], applications = [], toggleSavedJob } = useStore();
  const [searchParams] = useSearchParams();
  const rules = usePlatformRules();
  const categories = ['All Categories', ...rules.categories];

  const [search, setSearch] = useState(searchParams.get('q') || '');
  const [debouncedSearch, setDebouncedSearch] = useState(search);
  const [category, setCategory] = useState('All Categories');
  const [jobType, setJobType] = useState('All Types');
  const [sort, setSort] = useState('latest');
  const [selectedJob, setSelectedJob] = useState(null);
  const [applyJob, setApplyJob] = useState(null);
  const [toast, setToast] = useState('');
  const [result, setResult] = useState({ items: [], total: 0, page: 1, filters: null, loading: true, error: '' });
  const [loadingMore, setLoadingMore] = useState(false);

  // A new search from the header (?q=...) while this page is open replaces the search box.
  const urlQuery = searchParams.get('q') || '';
  const [lastUrlQuery, setLastUrlQuery] = useState(urlQuery);
  if (urlQuery !== lastUrlQuery) {
    setLastUrlQuery(urlQuery);
    setSearch(urlQuery);
  }

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(search), 300);
    return () => clearTimeout(timer);
  }, [search]);

  const filters = useMemo(() => ({
    q: debouncedSearch.trim(),
    category: category === 'All Categories' ? '' : category,
    workType: jobType === 'All Types' ? '' : jobType,
    sort,
    pageSize: PAGE_SIZE,
  }), [debouncedSearch, category, jobType, sort]);

  useEffect(() => {
    let cancelled = false;
    api.get('/jobs', filters)
      .then((data) => {
        if (!cancelled) {
          setResult({ items: data.items.map(mapJob), total: data.total, page: 1, filters, loading: false, error: '' });
        }
      })
      .catch((error) => {
        if (!cancelled) {
          setResult({ items: [], total: 0, page: 1, filters, loading: false, error: error.message });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [filters]);

  const filteredJobs = result.items;

  const isApplied = (jobId) =>
    applications.some((application) => application.jobId === jobId);

  const showToast = (message) => {
    setToast(message);
    window.clearTimeout(showToast.timer);
    showToast.timer = window.setTimeout(() => setToast(''), 2800);
  };

  const loadMore = async () => {
    setLoadingMore(true);
    try {
      const data = await api.get('/jobs', { ...filters, page: result.page + 1 });
      setResult((current) => {
        if (current.filters !== filters) return current; // the filters changed while loading
        const known = new Set(current.items.map((job) => job.id));
        const fresh = data.items.filter((job) => !known.has(job.id)).map(mapJob);
        return { ...current, items: [...current.items, ...fresh], total: data.total, page: data.page };
      });
    } catch (error) {
      showToast(error.message);
    } finally {
      setLoadingMore(false);
    }
  };

  const handleApply = (job) => {
    if (isApplied(job.id)) {
      showToast('You have already applied for this job.');
      return;
    }
    setSelectedJob(null);
    setApplyJob(job);
  };

  const handleSave = async (job) => {
    const outcome = await toggleSavedJob(job.id);
    showToast(outcome.message);
  };

  const getBudget = (budget) => budget || 'Negotiable';
  return (
    <div className="jobs-page">
      <div className="jobs-page-heading">
        <div>
          <span className="jobs-eyebrow">FIND YOUR NEXT OPPORTUNITY</span>
          <h1>Browse Jobs</h1>
          <p>Discover projects that match your skills and career goals.</p>
        </div>

        <div className="jobs-token-pill">
          <Coins size={18} />
          <span>{user?.tokens ?? 0} Tokens Available</span>
        </div>
      </div>

      <section className="jobs-search-panel">
        <div className="jobs-search-input">
          <Search size={19} />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by job title, company or skill..."
          />
          {search && (
            <button onClick={() => setSearch('')} aria-label="Clear search">
              <X size={17} />
            </button>
          )}
        </div>

        <div className="jobs-filter-row">
          <label className="jobs-select-wrap">
            <SlidersHorizontal size={16} />
            <select value={category} onChange={(e) => setCategory(e.target.value)}>
              {categories.map((item) => (
                <option key={item} value={item}>{item}</option>
              ))}
            </select>
            <ChevronDown size={15} />
          </label>

          <label className="jobs-select-wrap">
            <Briefcase size={16} />
            <select value={jobType} onChange={(e) => setJobType(e.target.value)}>
              {jobTypes.map((item) => (
                <option key={item} value={item}>{item}</option>
              ))}
            </select>
            <ChevronDown size={15} />
          </label>

          <label className="jobs-select-wrap jobs-sort-wrap">
            <select value={sort} onChange={(e) => setSort(e.target.value)}>
              <option value="latest">Most Recent</option>
              <option value="budget_high">Highest Budget</option>
              <option value="budget_low">Lowest Budget</option>
            </select>
            <ChevronDown size={15} />
          </label>
        </div>
      </section>

      <div className="jobs-results-heading">
        <div>
          <h2>Available Jobs</h2>
          <p>{result.loading ? 'Loading jobs…' : `${result.total} opportunities found`}</p>
        </div>
        <span className="jobs-results-count">{filteredJobs.length} shown</span>
      </div>

      {result.error && <div className="page-error">{result.error}</div>}

      <div className="jobs-list">
        {filteredJobs.map((job) => {
          const saved = savedJobs.includes(job.id);
          const applied = isApplied(job.id);

          return (
            <article className="job-card" key={job.id}>
              <div className="job-card-top">
                <div className="job-company-avatar">
                  {(job.company || 'C').slice(0, 1).toUpperCase()}
                </div>

                <div className="job-main-info">
                  <h3>{job.title}</h3>
                  <p>{job.company} <VerifiedBadge show={job.clientVerified} /></p>
                </div>

                <button
                  className={`job-bookmark-btn ${saved ? 'is-saved' : ''}`}
                  onClick={() => handleSave(job)}
                  aria-label={saved ? 'Remove saved job' : 'Save job'}
                  title={saved ? 'Remove saved job' : 'Save job'}
                >
                  {saved ? <BookmarkCheck size={19} /> : <Bookmark size={19} />}
                </button>
              </div>

              <div className="job-tags">
                <span>{job.category}</span>
                <span>{job.type}</span>
                {job.experience && <span>{job.experience}</span>}
              </div>

              <p className="job-description">
                {job.description}
              </p>

              <div className="job-skills">
                {(job.skills || []).slice(0, 5).map((skill) => (
                  <span key={skill}>{skill}</span>
                ))}
              </div>

              <div className="job-card-footer">
                <div className="job-meta">
                  <span>{getBudget(job.budget)}</span>
                  <span><Coins size={15} /> {job.tokensRequired} tokens to apply</span>
                  <span><Clock size={15} /> {job.postedAt || 'Recently posted'}</span>
                  {job.applicants !== undefined && (
                    <span><Users size={15} /> {job.applicants} applicants</span>
                  )}
                </div>

                <div className="job-card-actions">
                  <button
                    className="job-details-btn"
                    onClick={() => setSelectedJob(job)}
                  >
                    View Details
                  </button>

                  <button
                    className={`job-apply-btn ${applied ? 'already-applied' : ''}`}
                    onClick={() => handleApply(job)}
                    disabled={applied}
                  >
                    {applied ? (
                      <><CheckCircle2 size={15} /> Applied</>
                    ) : (
                      <><Send size={15} /> Apply Now</>
                    )}
                  </button>
                </div>
              </div>
            </article>
          );
        })}

        {!result.loading && filteredJobs.length === 0 && (
          <div className="jobs-empty-state">
            <div><Search size={27} /></div>
            <h3>No jobs found</h3>
            <p>Try changing your search or filters to find more opportunities.</p>
            <button
              onClick={() => {
                setSearch('');
                setCategory('All Categories');
                setJobType('All Types');
                setSort('latest');
              }}
            >
              Clear filters
            </button>
          </div>
        )}
      </div>

      {result.page * PAGE_SIZE < result.total && (
        <div className="load-more">
          <button type="button" onClick={loadMore} disabled={loadingMore}>
            {loadingMore ? 'Loading…' : 'Load more'}
          </button>
        </div>
      )}

      {selectedJob && (
        <div className="job-modal-overlay" onClick={() => setSelectedJob(null)}>
          <div className="job-details-modal" onClick={(e) => e.stopPropagation()}>
            <div className="job-modal-header">
              <div>
                <span className="jobs-eyebrow">JOB DETAILS</span>
                <h2>{selectedJob.title}</h2>
                <p>{selectedJob.company} <VerifiedBadge show={selectedJob.clientVerified} /></p>
              </div>
              <button onClick={() => setSelectedJob(null)} aria-label="Close">
                <X size={21} />
              </button>
            </div>

            <div className="job-modal-body">
              <div className="job-modal-stats">
                <div>
                  <Coins size={18} />
                  <span>Budget</span>
                  <strong>{getBudget(selectedJob.budget)}</strong>
                </div>
                <div>
                  <Briefcase size={18} />
                  <span>Job Type</span>
                  <strong>{selectedJob.type}</strong>
                </div>
                <div>
                  <CalendarDays size={18} />
                  <span>Posted</span>
                  <strong>{selectedJob.postedAt || 'Recently'}</strong>
                </div>
              </div>

              <h3>Project Description</h3>
              <p className="job-modal-description">
                {selectedJob.description}
              </p>

              <h3>Required Skills</h3>
              <div className="job-skills job-modal-skills">
                {(selectedJob.skills || []).map((skill) => (
                  <span key={skill}>{skill}</span>
                ))}
              </div>

              <h3>Details</h3>
              <p className="job-modal-description">
                {selectedJob.experience} · {selectedJob.paymentLabel} · {selectedJob.applicants} applicants
                {selectedJob.deadline && <> · Deadline {formatDate(selectedJob.deadline)}</>}
                {' '}· <strong>{selectedJob.tokensRequired} tokens to apply</strong>
              </p>
            </div>

            <div className="job-modal-footer">
              <button
                className="job-details-btn"
                onClick={() => handleSave(selectedJob)}
              >
                {savedJobs.includes(selectedJob.id) ? (
                  <><BookmarkCheck size={16} /> Saved</>
                ) : (
                  <><Bookmark size={16} /> Save Job</>
                )}
              </button>

              <button
                className="job-apply-btn"
                onClick={() => handleApply(selectedJob)}
                disabled={isApplied(selectedJob.id)}
              >
                {isApplied(selectedJob.id) ? 'Already Applied' : 'Apply for this Job'}
              </button>
            </div>
          </div>
        </div>
      )}

      {applyJob && (
        <ApplyDialog job={applyJob} onClose={() => setApplyJob(null)} onDone={showToast} />
      )}

      {toast && (
        <div className="jobs-toast">
          <CheckCircle2 size={18} />
          {toast}
        </div>
      )}
    </div>
  );
}
