import { useCallback, useEffect, useRef, useState } from 'react';
import { Bot, BookOpen, Check, Copy } from 'lucide-react';
import Markdown from './Markdown';
import GuideDocModal from './GuideDocModal';
import '../../pages/AIAssistant/index.css';
import './assistant.css';

function CopyButton({ text }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      // Clipboard access can be blocked; nothing else to do.
    }
  };
  return (
    <button type="button" className="ai-copy-button" onClick={copy}>
      {copied ? <><Check size={13} /> Copied</> : <><Copy size={13} /> Copy</>}
    </button>
  );
}

/** The section path starts with the page title ("Title > Heading"); show only the heading part. */
function sectionLabel(source) {
  const section = source.section || '';
  if (!section.startsWith(source.title)) return section;
  return section.slice(source.title.length).replace(/^\s*>\s*/, '');
}

/** Message list shared by the AI Assistant page and the floating chat widget. */
export default function AssistantMessages({ messages, welcome, compact = false }) {
  const endRef = useRef(null);
  const [openSource, setOpenSource] = useState(null);
  const closeSource = useCallback(() => setOpenSource(null), []);
  const last = messages[messages.length - 1];

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: 'nearest' });
  }, [messages.length, last?.content]);

  return (
    <div className={`ai-messages ${compact ? 'compact' : ''}`}>
      {welcome && (
        <div className="ai-message assistant">
          <div className="ai-message-avatar"><Bot size={17} /></div>
          <div className="ai-message-content">
            <div className="ai-message-label">SkillLink AI</div>
            <div className="ai-message-bubble"><Markdown text={welcome} /></div>
          </div>
        </div>
      )}

      {messages.map((msg) => (
        <div key={msg.id} className={`ai-message ${msg.role}`}>
          {msg.role === 'assistant' && <div className="ai-message-avatar"><Bot size={17} /></div>}
          <div className="ai-message-content">
            <div className="ai-message-label">{msg.role === 'assistant' ? 'SkillLink AI' : 'You'}</div>
            {msg.role === 'assistant' && msg.streaming && !msg.content ? (
              <div className="ai-typing" aria-label="The assistant is thinking"><span /><span /><span /></div>
            ) : (
              <div className={`ai-message-bubble ${msg.failed ? 'failed' : ''}`}>
                {msg.role === 'assistant'
                  ? <Markdown text={msg.content} />
                  : <div dir="auto" className="ai-user-text">{msg.content}</div>}
              </div>
            )}

            {msg.role === 'assistant' && !msg.streaming && msg.sources?.length > 0 && (
              <div className="ai-sources">
                <span>{msg.sources[0].language === 'ar' ? 'المصادر:' : 'Sources:'}</span>
                {msg.sources.map((source) => (
                  <button
                    type="button"
                    key={`${source.language}-${source.slug}-${source.section}`}
                    onClick={() => setOpenSource(source)}
                    dir="auto"
                  >
                    <BookOpen size={13} /> {source.title}{sectionLabel(source) ? ` › ${sectionLabel(source)}` : ''}
                  </button>
                ))}
              </div>
            )}

            {msg.role === 'assistant' && !msg.streaming && msg.content && !msg.failed && (
              <CopyButton text={msg.content} />
            )}
          </div>
        </div>
      ))}
      <div ref={endRef} />

      {openSource && <GuideDocModal source={openSource} onClose={closeSource} />}
    </div>
  );
}
