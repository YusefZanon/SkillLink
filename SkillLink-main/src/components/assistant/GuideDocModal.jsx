import { useEffect, useState } from 'react';
import { BookOpen, X } from 'lucide-react';
import { api } from '../../services/api';
import Markdown from './Markdown';

/** Shows a user-guide page that the assistant cited as a source. */
export default function GuideDocModal({ source, onClose }) {
  const [state, setState] = useState({ doc: null, error: '' });

  useEffect(() => {
    let cancelled = false;
    api.get(`/assistant/docs/${source.language}/${source.slug}`)
      .then((doc) => { if (!cancelled) setState({ doc, error: '' }); })
      .catch((error) => { if (!cancelled) setState({ doc: null, error: error.message }); });
    return () => { cancelled = true; };
  }, [source.language, source.slug]);

  useEffect(() => {
    const onKey = (event) => { if (event.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  // The guide body repeats the title as its first heading; the modal shows it in the header.
  const body = state.doc?.content.replace(/^#\s+.*\n/, '') ?? '';

  return (
    <div className="guide-modal-overlay" onClick={onClose}>
      <div
        className="guide-modal"
        role="dialog"
        aria-modal="true"
        aria-label={source.title}
        onClick={(event) => event.stopPropagation()}
        dir={source.language === 'ar' ? 'rtl' : 'ltr'}
      >
        <header>
          <BookOpen size={19} />
          <div>
            <span>{source.language === 'ar' ? 'دليل المستخدم' : 'USER GUIDE'}</span>
            <h2>{state.doc?.title || source.title}</h2>
          </div>
          <button type="button" onClick={onClose} aria-label="Close"><X size={20} /></button>
        </header>
        <div className="guide-modal-body">
          {!state.doc && !state.error && <p><span className="inline-spinner" /> Loading…</p>}
          {state.error && <p className="form-error">{state.error}</p>}
          {state.doc && <Markdown text={body} />}
        </div>
      </div>
    </div>
  );
}
