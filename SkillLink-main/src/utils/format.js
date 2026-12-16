export function timeAgo(value) {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  const seconds = Math.round((Date.now() - date.getTime()) / 1000);
  if (seconds < 45) return 'Just now';
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} minute${minutes === 1 ? '' : 's'} ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} hour${hours === 1 ? '' : 's'} ago`;
  const days = Math.round(hours / 24);
  if (days < 7) return `${days} day${days === 1 ? '' : 's'} ago`;
  return formatDate(value);
}

export function formatDate(value, withTime = false) {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    ...(withTime ? { hour: '2-digit', minute: '2-digit' } : {}),
  });
}

export function formatTime(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

export function chatDayLabel(value) {
  const date = new Date(value);
  const today = new Date();
  const yesterday = new Date();
  yesterday.setDate(today.getDate() - 1);
  if (date.toDateString() === today.toDateString()) return 'Today';
  if (date.toDateString() === yesterday.toDateString()) return 'Yesterday';
  return formatDate(value);
}

export function shortTime(value) {
  if (!value) return '';
  const date = new Date(value);
  const today = new Date();
  if (date.toDateString() === today.toDateString()) return formatTime(value);
  const diffDays = (today - date) / 86400000;
  if (diffDays < 7) return date.toLocaleDateString('en-US', { weekday: 'short' });
  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

export const APPLICATION_STATUS = {
  under_review: { label: 'Under Review', className: 'review' },
  shortlisted: { label: 'Shortlisted', className: 'interview' },
  accepted: { label: 'Accepted', className: 'accepted' },
  rejected: { label: 'Rejected', className: 'rejected' },
  withdrawn: { label: 'Withdrawn', className: 'pending' },
};

export const JOB_STATUS = {
  open: { label: 'Open', className: 'open' },
  in_progress: { label: 'In Progress', className: 'progress' },
  completed: { label: 'Completed', className: 'completed' },
  closed: { label: 'Closed', className: 'closed' },
};

export const CATEGORIES = [
  'Web Development', 'Mobile Development', 'UI/UX Design', 'Graphic Design',
  'Writing & Translation', 'Digital Marketing', 'Data & AI', 'Video & Animation', 'Other',
];

export function initials(name = '') {
  return name.split(' ').filter(Boolean).slice(0, 2).map((p) => p[0]).join('').toUpperCase() || '?';
}

/** API job -> the shape the existing pages use. */
export function mapJob(job) {
  return {
    ...job,
    logo: (job.company || 'C').slice(0, 1).toUpperCase(),
    type: job.workType,
    budget: job.budgetLabel,
    paymentLabel: job.paymentType === 'hourly' ? 'Hourly' : 'Fixed Price',
    experience: job.experienceLevel,
    postedAt: timeAgo(job.createdAt),
    applicants: job.applicantsCount,
    applied: Boolean(job.myApplicationStatus),
  };
}

export function mapApplication(application) {
  const status = APPLICATION_STATUS[application.status] || { label: application.status, className: 'pending' };
  return {
    ...application,
    statusKey: application.status,
    status: status.label,
    statusClass: status.className,
    appliedAt: application.createdAt,
  };
}

export function mapUser(user) {
  if (!user) return null;
  return { ...user, tokens: user.tokenBalance };
}
