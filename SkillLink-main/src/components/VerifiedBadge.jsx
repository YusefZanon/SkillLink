import { ShieldCheck } from 'lucide-react';

/** Shown next to people whose account was checked by an administrator. */
export default function VerifiedBadge({ show }) {
  if (!show) return null;
  return (
    <span className="verified-badge" title="Checked by the SkillLink team">
      <ShieldCheck size={13} /> Verified
    </span>
  );
}
