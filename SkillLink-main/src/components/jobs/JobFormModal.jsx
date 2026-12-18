import { useState } from 'react';
import { Plus, Save, X } from 'lucide-react';
import { api } from '../../services/api';
import { usePlatformRules } from '../../services/rules';

const emptyForm = {
  title: '',
  category: 'Web Development',
  workType: 'Remote',
  paymentType: 'fixed',
  budgetMin: '',
  budgetMax: '',
  experienceLevel: 'Intermediate',
  skills: [],
  deadline: '',
  description: '',
};

function todayIso() {
  const now = new Date();
  now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
  return now.toISOString().slice(0, 10);
}

/** Post a new project, or edit one (when `job` is given). */
export default function JobFormModal({ job, onClose, onSaved }) {
  const editing = Boolean(job);
  const { categories, applicationCost } = usePlatformRules();
  const [form, setForm] = useState(() => (job
    ? {
        title: job.title,
        category: job.category,
        workType: job.workType,
        paymentType: job.paymentType,
        budgetMin: String(job.budgetMin),
        budgetMax: String(job.budgetMax),
        experienceLevel: job.experienceLevel,
        skills: job.skills || [],
        deadline: job.deadline || '',
        description: job.description,
      }
    : emptyForm));
  const [skillInput, setSkillInput] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  // The server's list, plus the current value so the select is never empty while it loads.
  const categoryOptions = categories.includes(form.category) ? categories : [form.category, ...categories];
  const needsApproval = !editing || job.status !== 'open'
    || form.title.trim() !== job.title || form.description.trim() !== job.description || form.category !== job.category;

  const set = (field) => (event) => setForm((current) => ({ ...current, [field]: event.target.value }));

  const addSkill = () => {
    const skill = skillInput.trim();
    setSkillInput('');
    if (!skill || form.skills.length >= 15) return;
    if (form.skills.some((s) => s.toLowerCase() === skill.toLowerCase())) return;
    setForm((current) => ({ ...current, skills: [...current.skills, skill] }));
  };

  const removeSkill = (skill) => setForm((current) => ({
    ...current, skills: current.skills.filter((s) => s !== skill),
  }));

  const submit = async (event) => {
    event.preventDefault();
    const budgetMin = Number(form.budgetMin);
    const budgetMax = Number(form.budgetMax);
    if (budgetMax < budgetMin) {
      setError('Maximum budget must be greater than or equal to the minimum budget.');
      return;
    }
    const payload = {
      title: form.title.trim(),
      description: form.description.trim(),
      category: form.category,
      workType: form.workType,
      paymentType: form.paymentType,
      budgetMin,
      budgetMax,
      experienceLevel: form.experienceLevel,
      skills: form.skills,
      deadline: form.deadline || null,
    };
    setSaving(true);
    setError('');
    try {
      const saved = editing ? await api.put(`/jobs/${job.id}`, payload) : await api.post('/jobs', payload);
      onSaved(saved, saved.status === 'pending' ? 'Project sent for approval.' : 'Project updated.');
    } catch (err) {
      setError(err.message);
      setSaving(false);
    }
  };

  return (
    <div className="client-modal-overlay" onClick={onClose}>
      <div className="client-modal client-job-form" onClick={(e) => e.stopPropagation()} role="dialog" aria-modal="true">
        <div className="client-modal-heading">
          <div>
            <h2>{editing ? 'Edit Project' : 'Post a New Project'}</h2>
            <p>{editing ? 'Update the details of your project.' : 'Tell freelancers what you need help with.'}</p>
          </div>
          <button type="button" onClick={onClose} aria-label="Close modal"><X size={20} /></button>
        </div>

        <form onSubmit={submit}>
          <label>
            Project Title
            <input
              required
              minLength={5}
              maxLength={160}
              placeholder="e.g. Build a React website"
              value={form.title}
              onChange={set('title')}
            />
          </label>

          <div className="client-modal-row">
            <label>
              Category
              <select value={form.category} onChange={set('category')}>
                {categoryOptions.map((category) => <option key={category}>{category}</option>)}
              </select>
            </label>
            <label>
              Work Type
              <select value={form.workType} onChange={set('workType')}>
                <option>Remote</option>
                <option>Hybrid</option>
                <option>Onsite</option>
              </select>
            </label>
          </div>

          <div className="client-modal-row">
            <label>
              Payment Type
              <select value={form.paymentType} onChange={set('paymentType')}>
                <option value="fixed">Fixed price</option>
                <option value="hourly">Hourly</option>
              </select>
            </label>
            <label>
              Experience Level
              <select value={form.experienceLevel} onChange={set('experienceLevel')}>
                <option>Entry Level</option>
                <option>Intermediate</option>
                <option>Expert</option>
              </select>
            </label>
          </div>

          <div className="client-modal-row">
            <label>
              Minimum Budget (USD)
              <input required type="number" min="0" max="1000000" value={form.budgetMin} onChange={set('budgetMin')} placeholder="300" />
            </label>
            <label>
              Maximum Budget (USD)
              <input required type="number" min="1" max="1000000" value={form.budgetMax} onChange={set('budgetMax')} placeholder="500" />
            </label>
          </div>
          {applicationCost !== null && (
            <p className="client-form-hint">Posting is free. Freelancers pay {applicationCost} tokens to apply.</p>
          )}

          <label>
            Required Skills <small>({form.skills.length}/15)</small>
            <div className="client-skill-input">
              <input
                value={skillInput}
                onChange={(e) => setSkillInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ',') {
                    e.preventDefault();
                    addSkill();
                  }
                }}
                placeholder="Type a skill and press Enter"
                maxLength={60}
              />
              <button type="button" onClick={addSkill}>Add</button>
            </div>
          </label>
          {form.skills.length > 0 && (
            <div className="client-skill-tags">
              {form.skills.map((skill) => (
                <span key={skill}>
                  {skill}
                  <button type="button" onClick={() => removeSkill(skill)} aria-label={`Remove ${skill}`}><X size={12} /></button>
                </span>
              ))}
            </div>
          )}

          <label>
            Deadline <small>(optional)</small>
            <input type="date" min={todayIso()} value={form.deadline} onChange={set('deadline')} />
          </label>

          <label>
            Project Description
            <textarea
              required
              minLength={20}
              maxLength={5000}
              rows={5}
              placeholder="Describe the work, the deliverables and anything the freelancer needs to know..."
              value={form.description}
              onChange={set('description')}
            />
          </label>

          <p className="client-form-hint">
            {needsApproval
              ? 'The SkillLink team checks the project before freelancers can see it.'
              : 'These changes are visible immediately. A new title, description or category needs approval again.'}
          </p>
          {error && <p className="form-error" role="alert">{error}</p>}

          <div className="client-modal-actions">
            <button type="button" className="client-cancel-button" onClick={onClose}>Cancel</button>
            <button type="submit" className="client-primary-button" disabled={saving}>
              {needsApproval ? <><Plus size={16} /> Send for Approval</> : <><Save size={16} /> Save Changes</>}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
