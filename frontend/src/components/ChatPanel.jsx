import { useState, useEffect, useRef, useCallback } from 'react';
import styles from './ChatPanel.module.css';
import { streamChat } from '../api';

/* ── Markdown-lite renderer ── */
function renderMarkdown(text) {
  return text
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.+?)\*/g, '<em>$1</em>')
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/^[-•]\s+(.+)$/gm, '<li>$1</li>')
    .replace(/(<li>[\s\S]+?<\/li>)/g, '<ul>$1</ul>')
    .replace(/\n{2,}/g, '</p><p style="margin-top:6px">')
    .replace(/\n/g, '<br/>');
}

/* ── Message Components ── */
function UserBubble({ text }) {
  return (
    <div className={styles.msgRow + ' ' + styles.user}>
      <div className={styles.bubble + ' ' + styles.userBubble}>{text}</div>
      <div className={styles.avatar + ' ' + styles.userAvatar}>👤</div>
    </div>
  );
}

function AgentBubble({ html, streaming }) {
  return (
    <div className={styles.msgRow + ' ' + styles.agent}>
      <div className={styles.avatar + ' ' + styles.agentAvatar}>A</div>
      <div
        className={styles.bubble + ' ' + styles.agentBubble}
        dangerouslySetInnerHTML={{ __html: html || '' }}
      />
      {streaming && <span className={styles.cursor} />}
    </div>
  );
}

function ToolIndicator({ tool, status }) {
  const labels = {
    read_resume: 'Reading resume',
    edit_resume: 'Editing resume',
    get_resume_structure: 'Analyzing structure',
  };
  return (
    <div className={styles.toolIndicator}>
      {status === 'running'
        ? <span className={styles.toolSpinner} />
        : <span className={styles.toolDone}>✓</span>
      }
      <span>
        {status === 'running' ? 'Using' : 'Used'}{' '}
        <span className={styles.toolName}>{labels[tool] || tool}</span>
      </span>
    </div>
  );
}

function EmptyState() {
  return (
    <div className={styles.empty}>
      <div className={styles.emptyIcon}>🎯</div>
      <p>Upload your resume and paste a job description to begin.</p>
      <p className={styles.emptySub}>
        Alex will read your resume, identify gaps versus the JD, and ask you one
        targeted question at a time.
      </p>
    </div>
  );
}

/* ── Main ChatPanel ── */
export default function ChatPanel({ sessionId, openingMessage, onLatexUpdate, sessionActive }) {
  const [messages, setMessages] = useState([]); // {id, type: 'user'|'agent'|'tool', ...}
  const [input, setInput] = useState('');
  const [streaming, setStreaming] = useState(false);
  const bottomRef = useRef(null);
  const inputRef  = useRef(null);
  const hasStarted = useRef(false);

  // Initialize chat when session starts
  useEffect(() => {
    if (sessionActive && openingMessage && !hasStarted.current) {
      hasStarted.current = true;
      setMessages([{ id: 'open', type: 'agent', html: renderMarkdown(openingMessage) }]);
      // Kick off the first analysis automatically
      triggerAgentMessage('Please read the resume now and analyze it against the job description. Then ask me your first targeted question about a gap you found.');
    }
  }, [sessionActive, openingMessage]);

  // Auto-scroll
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const triggerAgentMessage = useCallback(async (msgText) => {
    if (!sessionId || streaming) return;
    setStreaming(true);

    const agentId = `agent-${Date.now()}`;
    setMessages(prev => [...prev, { id: agentId, type: 'agent', html: '', _streaming: true }]);

    const decoder = new TextDecoder();
    let buffer = '';
    let textBuffer = '';
    let activeTools = {}; // tool → id

    try {
      const reader = await streamChat(sessionId, msgText);
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop();

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue;
          const raw = line.slice(6).trim();
          if (!raw) continue;
          let evt;
          try { evt = JSON.parse(raw); } catch { continue; }

          if (evt.type === 'text') {
            textBuffer += evt.content;
            const rendered = renderMarkdown(textBuffer);
            setMessages(prev => prev.map(m =>
              m.id === agentId ? { ...m, html: rendered } : m
            ));
          } else if (evt.type === 'tool_call') {
            const toolId = `tool-${evt.tool}-${Date.now()}`;
            activeTools[evt.tool] = toolId;
            setMessages(prev => [
              ...prev.filter(m => m.id !== agentId),
              { id: toolId, type: 'tool', tool: evt.tool, status: 'running' },
              { id: agentId, type: 'agent', html: textBuffer ? renderMarkdown(textBuffer) : '', _streaming: true },
            ]);
          } else if (evt.type === 'tool_result') {
            const toolId = activeTools[evt.tool];
            if (toolId) {
              setMessages(prev => prev.map(m =>
                m.id === toolId ? { ...m, status: 'done' } : m
              ));
            }
          } else if (evt.type === 'latex_update') {
            onLatexUpdate?.(evt.content);
          } else if (evt.type === 'done') {
            break;
          }
        }
      }
    } catch (err) {
      setMessages(prev => prev.map(m =>
        m.id === agentId ? { ...m, html: `<em>Error: ${err.message}</em>` } : m
      ));
    } finally {
      setMessages(prev => prev.map(m =>
        m.id === agentId ? { ...m, _streaming: false } : m
      ));
      setStreaming(false);
      inputRef.current?.focus();
    }
  }, [sessionId, streaming, onLatexUpdate]);

  const sendMessage = useCallback(async () => {
    const text = input.trim();
    if (!text || streaming || !sessionId) return;
    setInput('');

    // Add user message
    setMessages(prev => [...prev, { id: `user-${Date.now()}`, type: 'user', text }]);
    await triggerAgentMessage(text);
  }, [input, streaming, sessionId, triggerAgentMessage]);

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const autoResize = (e) => {
    e.target.style.height = 'auto';
    e.target.style.height = Math.min(e.target.scrollHeight, 120) + 'px';
  };

  return (
    <section className={styles.panel}>
      <div className={styles.header}>
        <h2 className={styles.title}>Alex · Your ATS Consultant</h2>
        <p className={styles.subtitle}>Powered by Gemini · 20 years of recruiting expertise</p>
      </div>

      <div className={styles.messages}>
        {!sessionActive ? (
          <EmptyState />
        ) : (
          messages.map(msg => {
            if (msg.type === 'user') return <UserBubble key={msg.id} text={msg.text} />;
            if (msg.type === 'tool') return <ToolIndicator key={msg.id} tool={msg.tool} status={msg.status} />;
            return <AgentBubble key={msg.id} html={msg.html} streaming={msg._streaming} />;
          })
        )}
        <div ref={bottomRef} />
      </div>

      {/* Typing indicator */}
      {streaming && (
        <div className={styles.typingWrap}>
          <div className={styles.typingDots}>
            <span /><span /><span />
          </div>
        </div>
      )}

      <div className={styles.inputArea}>
        <textarea
          ref={inputRef}
          className={styles.input}
          placeholder={sessionActive ? "Answer Alex's question, or type anything…" : 'Start a session first…'}
          rows={1}
          disabled={!sessionActive || streaming}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          onInput={autoResize}
        />
        <button
          className={styles.sendBtn}
          disabled={!sessionActive || streaming || !input.trim()}
          onClick={sendMessage}
          aria-label="Send"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round">
            <path d="M22 2L11 13M22 2L15 22 11 13 2 9l20-7z" />
          </svg>
        </button>
      </div>
    </section>
  );
}
