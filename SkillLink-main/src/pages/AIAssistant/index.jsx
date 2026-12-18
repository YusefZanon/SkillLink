import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Bot, Send, Sparkles, Zap, MessageSquare, Plus, Square, Trash2, HelpCircle
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { usePlatformRules } from '../../services/rules';
import AssistantMessages from '../../components/assistant/AssistantMessages';
import useAssistantChat from '../../components/assistant/useAssistantChat';
import { quickActionsFor, welcomeText } from '../../components/assistant/prompts';
import { shortTime } from '../../utils/format';
import './index.css';

const MAX_QUESTION = 1000;

export default function AIAssistant() {
  const { user } = useAuth();
  const { assistantCost } = usePlatformRules();
  const [searchParams] = useSearchParams();
  const initialSession = searchParams.get('s');
  const chat = useAssistantChat({ withSessions: true });
  const { openSession } = chat;
  const [input, setInput] = useState('');

  // Open a chat passed in the URL (for example from the floating widget).
  useEffect(() => {
    if (initialSession) openSession(initialSession);
  }, [initialSession, openSession]);

  const submit = (text = input) => {
    if (!text.trim() || chat.sending) return;
    chat.send(text);
    setInput('');
  };

  const removeSession = (session) => {
    if (window.confirm(`Delete the chat "${session.title}"?`)) chat.deleteSession(session.id);
  };

  const quickActions = quickActionsFor(user?.role);

  return (
    <section className="ai-page">
      <div className="ai-heading">
        <div>
          <div className="ai-title-row">
            <div className="ai-heading-icon"><Sparkles size={22} /></div>
            <h1>AI Assistant</h1>
          </div>
          <p>Ask how to use SkillLink. Answers come from the official user guide, in English or Arabic.</p>
        </div>
        <button className="ai-new-chat" onClick={chat.newChat}>
          <Plus size={17} /> New Chat
        </button>
      </div>

      <div className="ai-workspace">
        <div className="ai-chat-panel">
          <div className="ai-chat-top">
            <div className="ai-bot-avatar"><Bot size={23} /></div>
            <div>
              <strong>SkillLink Assistant</strong>
              <span><i /> Runs locally · Answers from the user guide</span>
            </div>
          </div>

          <AssistantMessages messages={chat.messages} welcome={welcomeText(user)} />
          {chat.error && <p className="form-error" role="alert" style={{ padding: '0 20px' }}>{chat.error}</p>}

          <form
            className="ai-input-area"
            onSubmit={(event) => {
              event.preventDefault();
              submit();
            }}
          >
            <input
              value={input}
              onChange={(event) => setInput(event.target.value)}
              maxLength={MAX_QUESTION}
              placeholder="Ask a question about SkillLink… / اسأل عن SkillLink…"
              aria-label="Message the AI assistant"
              dir="auto"
            />
            {chat.sending ? (
              <button type="button" className="ai-stop-button" onClick={chat.stop} aria-label="Stop answer">
                <Square size={16} />
              </button>
            ) : (
              <button type="submit" disabled={!input.trim()} aria-label="Send">
                <Send size={18} />
              </button>
            )}
          </form>
          <p className="ai-disclaimer">
            The assistant only answers questions about SkillLink and may make mistakes. Check the cited guide pages.
          </p>
        </div>

        <aside className="ai-tools-panel">
          <div className="ai-tools-heading">
            <Sparkles size={18} />
            <h2>Quick Actions</h2>
          </div>
          <p>Common questions from the user guide.</p>

          <div className="ai-suggestions">
            {quickActions.map((item) => (
              <button
                key={item.title}
                className="ai-suggestion-card"
                onClick={() => submit(item.prompt)}
                disabled={chat.sending}
                dir="auto"
              >
                <div className="ai-suggestion-icon"><HelpCircle size={19} /></div>
                <div>
                  <strong>{item.title}</strong>
                  <span>{item.prompt}</span>
                </div>
                <span className="ai-suggestion-arrow">→</span>
              </button>
            ))}
          </div>

          <div className="ai-tips-card">
            <div className="ai-tip-icon"><MessageSquare size={19} /></div>
            <strong>Recent chats</strong>
            {chat.sessions.length === 0 ? (
              <p>Your conversations with the assistant are saved here.</p>
            ) : (
              <div className="ai-history-list">
                {chat.sessions.map((session) => (
                  <div
                    key={session.id}
                    className={`ai-history-item ${session.id === chat.sessionId ? 'active' : ''}`}
                  >
                    <button type="button" onClick={() => openSession(session.id)} disabled={chat.sending}>
                      <strong dir="auto">{session.title}</strong>
                      <small>{shortTime(session.updatedAt)}</small>
                    </button>
                    <button
                      type="button"
                      className="ai-history-delete"
                      onClick={() => removeSession(session)}
                      aria-label={`Delete chat ${session.title}`}
                      title="Delete chat"
                    >
                      <Trash2 size={15} />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="ai-usage-card">
            <Zap size={17} />
            <div>
              <strong>{user?.role === 'admin' ? 'Free for administrators' : `${assistantCost ?? '…'} tokens per answer`}</strong>
              <span>Greetings and questions it cannot answer are free</span>
            </div>
          </div>
        </aside>
      </div>
    </section>
  );
}
