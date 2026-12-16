import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  BookOpen, Upload, Plus, RefreshCw, Edit3, Trash2, X, Save, CheckCircle2, Clock, Eye
} from 'lucide-react';
import { api } from '../../services/api';
import { timeAgo } from '../../utils/format';
import Markdown from '../../components/assistant/Markdown';
import '../../components/assistant/assistant.css';
import './admin.css';

const emptyDraft = { id: null, slug: '', language: 'en', title: '', content: '' };

function stripTitle(content) {
  return content.replace(/^#\s+.*\n+/, '');
}

export default function KnowledgeBase() {
  const [documents, setDocuments] = useState([]);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState('');
  const [language, setLanguage] = useState('all');
  const [draft, setDraft] = useState(null);
  const [preview, setPreview] = useState(false);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState('');
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState('');
  const fileRef = useRef(null);

  const load = useCallback(() => api.get('/admin/kb/documents')
    .then((docs) => {
      setDocuments(docs);
      setError('');
    })
    .catch((err) => setError(err.message))
    .finally(() => setLoaded(true)), []);

  useEffect(() => {
    load();
  }, [load]);

  const showToast = (message) => {
    setToast(message);
    window.clearTimeout(showToast.timer);
    showToast.timer = window.setTimeout(() => setToast(''), 3200);
  };

  const visible = useMemo(
    () => (language === 'all' ? documents : documents.filter((d) => d.language === language)),
    [documents, language],
  );
  const pending = documents.filter((d) => !d.indexed).length;

  const openNew = () => {
    setDraft(emptyDraft);
    setPreview(false);
    setFormError('');
  };

  const openEdit = async (doc) => {
    setFormError('');
    try {
      const detail = await api.get(`/admin/kb/documents/${doc.id}`);
      setDraft({
        id: detail.id,
        slug: detail.slug,
        language: detail.language,
        title: detail.title,
        content: stripTitle(detail.content),
        source: detail.source,
      });
      setPreview(false);
    } catch (err) {
      showToast(err.message);
    }
  };

  const save = async (event) => {
    event.preventDefault();
    setSaving(true);
    setFormError('');
    const body = { title: draft.title.trim(), content: draft.content };
    try {
      if (draft.id) {
        await api.put(`/admin/kb/documents/${draft.id}`, body);
        showToast('Guide page saved and re-indexed.');
      } else {
        await api.post('/admin/kb/documents', { ...body, slug: draft.slug.trim(), language: draft.language });
        showToast('Guide page created and indexed.');
      }
      setDraft(null);
      await load();
    } catch (err) {
      setFormError(err.message);
      if (err.status === 502) await load(); // saved, but indexing failed
    } finally {
      setSaving(false);
    }
  };

  const remove = async (doc) => {
    if (!window.confirm(`Delete "${doc.title}" (${doc.language.toUpperCase()})? The assistant will stop using it.`)) return;
    setBusy(true);
    try {
      await api.delete(`/admin/kb/documents/${doc.id}`);
      showToast('Guide page deleted.');
      await load();
    } catch (err) {
      showToast(err.message);
    } finally {
      setBusy(false);
    }
  };

  const reindex = async (force) => {
    if (force && !window.confirm('Re-index every guide page? This can take a minute.')) return;
    setBusy(true);
    try {
      const result = await api.post(`/admin/kb/reindex${force ? '?force=true' : ''}`);
      showToast(`Indexed ${result.documentsIndexed} page(s), ${result.chunks} chunk(s).`);
      await load();
    } catch (err) {
      showToast(err.message);
    } finally {
      setBusy(false);
    }
  };

  const upload = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    if (!/\.(md|markdown)$/i.test(file.name)) {
      showToast('Please choose a Markdown (.md) file.');
      return;
    }
    if (file.size > 200000) {
      showToast('The file is too large (max 200 KB).');
      return;
    }
    setBusy(true);
    try {
      const markdown = await file.text();
      const created = await api.post('/admin/kb/documents', { markdown });
      showToast(`"${created.title}" uploaded and indexed.`);
      await load();
    } catch (err) {
      showToast(err.message);
      if (err.status === 502) await load();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="admin-page">
      <div className="admin-heading">
        <div>
          <span className="admin-eyebrow">ADMINISTRATION</span>
          <h1>Knowledge Base</h1>
          <p>The user guide pages the AI assistant answers from, in English and Arabic.</p>
        </div>
        <div className="admin-heading-actions">
          <button className="admin-button secondary" onClick={() => reindex(false)} disabled={busy}>
            <RefreshCw size={16} /> Index pending
          </button>
          <button className="admin-button secondary" onClick={() => reindex(true)} disabled={busy}>
            <RefreshCw size={16} /> Re-index all
          </button>
          <button className="admin-button secondary" onClick={() => fileRef.current?.click()} disabled={busy}>
            <Upload size={16} /> Upload .md
          </button>
          <input ref={fileRef} type="file" accept=".md,.markdown,text/markdown" hidden onChange={upload} />
          <button className="admin-button" onClick={openNew} disabled={busy}>
            <Plus size={16} /> New page
          </button>
        </div>
      </div>

      <p className="admin-help">
        Uploaded files need front matter with <code>slug</code>, <code>language</code> (<code>en</code> or <code>ar</code>)
        and <code>title</code>. Use <code>##</code> headings to split a page into sections: each section is searched separately.
        Built-in pages can be edited but not deleted.
      </p>

      <div className="admin-toolbar">
        <div className="admin-segment" role="tablist">
          {[['all', 'All'], ['en', 'English'], ['ar', 'العربية']].map(([value, label]) => (
            <button
              key={value}
              role="tab"
              aria-selected={language === value}
              className={language === value ? 'active' : ''}
              onClick={() => setLanguage(value)}
            >
              {label}
            </button>
          ))}
        </div>
        <span className="admin-muted">
          {documents.length} pages · {pending ? `${pending} waiting to be indexed` : 'all indexed'}
        </span>
      </div>

      {error && <div className="page-error">{error}</div>}

      <div className="admin-card admin-table-card">
        <table className="admin-table">
          <thead>
            <tr>
              <th>Page</th>
              <th>Language</th>
              <th>Source</th>
              <th>Chunks</th>
              <th>Index</th>
              <th>Updated</th>
              <th aria-label="Actions" />
            </tr>
          </thead>
          <tbody>
            {!loaded && <tr><td colSpan={7}><span className="inline-spinner" /> Loading…</td></tr>}
            {loaded && visible.length === 0 && (
              <tr><td colSpan={7} className="admin-muted">No guide pages yet.</td></tr>
            )}
            {visible.map((doc) => (
              <tr key={doc.id}>
                <td>
                  <div className="admin-doc-cell" dir="auto">
                    <BookOpen size={16} />
                    <div>
                      <strong>{doc.title}</strong>
                      <span>{doc.slug}</span>
                    </div>
                  </div>
                </td>
                <td>{doc.language === 'ar' ? 'العربية' : 'English'}</td>
                <td><span className={`admin-role ${doc.source === 'admin' ? 'client' : 'freelancer'}`}>{doc.source === 'admin' ? 'Edited' : 'Built-in'}</span></td>
                <td>{doc.chunks}</td>
                <td>
                  {doc.indexed
                    ? <span className="admin-pill ok"><CheckCircle2 size={13} /> Indexed</span>
                    : <span className="admin-pill warn"><Clock size={13} /> Pending</span>}
                </td>
                <td>{timeAgo(doc.updatedAt)}</td>
                <td className="admin-actions-cell">
                  <button className="admin-icon-button" onClick={() => openEdit(doc)} title="Edit" aria-label={`Edit ${doc.title}`}>
                    <Edit3 size={15} />
                  </button>
                  <button
                    className="admin-icon-button danger"
                    onClick={() => remove(doc)}
                    disabled={busy}
                    title="Delete"
                    aria-label={`Delete ${doc.title}`}
                  >
                    <Trash2 size={15} />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {draft && (
        <div className="admin-modal-overlay" onClick={() => !saving && setDraft(null)}>
          <form className="admin-modal wide" onSubmit={save} onClick={(e) => e.stopPropagation()}>
            <div className="admin-modal-head">
              <h2>{draft.id ? 'Edit guide page' : 'New guide page'}</h2>
              <button type="button" onClick={() => setDraft(null)} aria-label="Close"><X size={20} /></button>
            </div>

            <div className="admin-form-row">
              <label>
                Slug
                <input
                  value={draft.slug}
                  onChange={(e) => setDraft({ ...draft, slug: e.target.value.toLowerCase() })}
                  disabled={Boolean(draft.id)}
                  required
                  pattern="[a-z0-9][a-z0-9\-]{1,99}"
                  placeholder="e.g. payments-faq"
                  title="Lowercase letters, numbers and dashes"
                />
              </label>
              <label>
                Language
                <select
                  value={draft.language}
                  onChange={(e) => setDraft({ ...draft, language: e.target.value })}
                  disabled={Boolean(draft.id)}
                >
                  <option value="en">English</option>
                  <option value="ar">العربية</option>
                </select>
              </label>
            </div>

            <label>
              Title
              <input
                value={draft.title}
                onChange={(e) => setDraft({ ...draft, title: e.target.value })}
                required
                maxLength={200}
                dir="auto"
              />
            </label>

            <div className="admin-editor-tabs">
              <button type="button" className={!preview ? 'active' : ''} onClick={() => setPreview(false)}>
                <Edit3 size={14} /> Write
              </button>
              <button type="button" className={preview ? 'active' : ''} onClick={() => setPreview(true)}>
                <Eye size={14} /> Preview
              </button>
            </div>
            {preview ? (
              <div className="admin-preview" dir={draft.language === 'ar' ? 'rtl' : 'ltr'}>
                <Markdown text={draft.content} />
              </div>
            ) : (
              <textarea
                value={draft.content}
                onChange={(e) => setDraft({ ...draft, content: e.target.value })}
                rows={16}
                required
                dir={draft.language === 'ar' ? 'rtl' : 'ltr'}
                placeholder={'## Section heading\n\nWrite the guide content in Markdown...'}
              />
            )}

            {formError && <p className="form-error" role="alert">{formError}</p>}

            <div className="admin-modal-actions">
              <button type="button" className="admin-button secondary" onClick={() => setDraft(null)} disabled={saving}>
                Cancel
              </button>
              <button type="submit" className="admin-button" disabled={saving}>
                <Save size={16} /> {saving ? 'Saving and indexing…' : 'Save'}
              </button>
            </div>
          </form>
        </div>
      )}

      {toast && <div className="admin-toast">{toast}</div>}
    </div>
  );
}
