import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Coins, Send, X } from 'lucide-react';
import { useStore } from '../../context/StoreContext';
import './ApplyDialog.css';

/** Confirms an application: shows the token cost and takes an optional cover letter. */
export default function ApplyDialog({ job, onClose, onDone }) {
  const { user, applyToJob } = useStore();
  const [coverLetter, setCoverLetter] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const balance = user?.tokens ?? 0;
  const enough = balance >= job.tokensRequired;

  async function submit(event) {
    event.preventDefault();
    setSubmitting(true);
    setError('');
    const result = await applyToJob(job.id, coverLetter.trim());
    setSubmitting(false);
    if (result.success) {
      onDone?.(result.message);
      onClose();
    } else {
      setError(result.message);
    }
  }

  return (
    <div className="apply-dialog-overlay" onClick={onClose}>
      <form
        className="apply-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="apply-dialog-title"
        onClick={(event) => event.stopPropagation()}
        onSubmit={submit}
      >
        <div className="apply-dialog-head">
          <div>
            <span>APPLY FOR THIS JOB</span>
            <h2 id="apply-dialog-title">{job.title}</h2>
            <p>{job.company}</p>
          </div>
          <button type="button" onClick={onClose} aria-label="Close"><X size={20} /></button>
        </div>

        <div className={`apply-dialog-cost ${enough ? '' : 'insufficient'}`}>
          <Coins size={18} />
          <div>
            <strong>{job.tokensRequired} tokens</strong> will be deducted.
            <small>Your balance: {balance} tokens{enough ? ` → ${balance - job.tokensRequired} after applying` : ''}</small>
          </div>
        </div>

        <label className="apply-dialog-label" htmlFor="cover-letter">
          Cover letter <span>(optional)</span>
        </label>
        <textarea
          id="cover-letter"
          rows={6}
          maxLength={5000}
          value={coverLetter}
          onChange={(event) => setCoverLetter(event.target.value)}
          placeholder="Introduce yourself and explain why you are a good fit for this project..."
        />

        {!enough && (
          <p className="form-error">
            Not enough tokens. <Link to="/tokens" onClick={onClose}>Visit the Token Store</Link>.
          </p>
        )}
        {error && <p className="form-error" role="alert">{error}</p>}

        <div className="apply-dialog-actions">
          <button type="button" className="apply-dialog-cancel" onClick={onClose}>Cancel</button>
          <button type="submit" className="apply-dialog-submit" disabled={!enough || submitting}>
            <Send size={16} /> {submitting ? 'Submitting…' : 'Submit application'}
          </button>
        </div>
      </form>
    </div>
  );
}
