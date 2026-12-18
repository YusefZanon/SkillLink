import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Bot, Maximize2, MessageCircle, Plus, Send, Square, X } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { usePlatformRules } from '../../services/rules';
import AssistantMessages from './AssistantMessages';
import useAssistantChat from './useAssistantChat';
import { quickActionsFor, welcomeText } from './prompts';
import './ChatWidget.css';

/** Floating assistant chat available on every page (except the full AI Assistant page). */
export default function ChatWidget() {
  const { user } = useAuth();
  const { assistantCost } = usePlatformRules();
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState('');
  const chat = useAssistantChat();

  const submit = (text = input) => {
    if (!text.trim() || chat.sending) return;
    chat.send(text);
    setInput('');
  };

  return (
    <>
      {open && (
        <div className="chat-widget-panel" role="dialog" aria-label="SkillLink Assistant">
          <header className="chat-widget-header">
            <div className="chat-widget-avatar"><Bot size={19} /></div>
            <div className="chat-widget-title">
              <strong>SkillLink Assistant</strong>
              <span>
                Answers from the user guide
                {user?.role !== 'admin' && assistantCost !== null && ` · ${assistantCost} tokens each`}
              </span>
            </div>
            <button type="button" onClick={chat.newChat} title="New chat" aria-label="New chat">
              <Plus size={17} />
            </button>
            <Link
              to={chat.sessionId ? `/ai-assistant?s=${chat.sessionId}` : '/ai-assistant'}
              title="Open full page"
              aria-label="Open the AI Assistant page"
              onClick={() => setOpen(false)}
            >
              <Maximize2 size={16} />
            </Link>
            <button type="button" onClick={() => setOpen(false)} title="Close" aria-label="Close assistant">
              <X size={18} />
            </button>
          </header>

          <div className="chat-widget-body">
            <AssistantMessages messages={chat.messages} welcome={welcomeText(user)} compact />
            {chat.messages.length === 0 && (
              <div className="chat-widget-suggestions">
                {quickActionsFor(user?.role).map((item) => (
                  <button type="button" key={item.title} onClick={() => submit(item.prompt)} dir="auto">
                    {item.title}
                  </button>
                ))}
              </div>
            )}
          </div>

          <form
            className="chat-widget-input"
            onSubmit={(event) => {
              event.preventDefault();
              submit();
            }}
          >
            <input
              value={input}
              onChange={(event) => setInput(event.target.value)}
              maxLength={1000}
              placeholder="Ask about SkillLink…"
              aria-label="Ask the assistant"
              dir="auto"
            />
            {chat.sending ? (
              <button type="button" className="stop" onClick={chat.stop} aria-label="Stop answer">
                <Square size={15} />
              </button>
            ) : (
              <button type="submit" disabled={!input.trim()} aria-label="Send">
                <Send size={16} />
              </button>
            )}
          </form>
        </div>
      )}

      <button
        type="button"
        className={`chat-widget-fab ${open ? 'open' : ''}`}
        onClick={() => setOpen((value) => !value)}
        aria-label={open ? 'Close the AI assistant' : 'Open the AI assistant'}
        aria-expanded={open}
      >
        {open ? <X size={24} /> : <MessageCircle size={24} />}
      </button>
    </>
  );
}
