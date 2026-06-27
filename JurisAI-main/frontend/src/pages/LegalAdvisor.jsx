import {
  BookOpen,
  Copy,
  FileText,
  RotateCcw,
  Send,
  Trash2,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import {
  apiDeleteSession,
  apiExportPdf,
  apiLegalAdvice,
} from "../api/services";
import DemoBanner from "../components/DemoBanner.jsx";

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

/** Animated typing dots while the bot is thinking */
function TypingIndicator() {
  return (
    <div className="bubble-row">
      <div className="bubble bot typing-bubble">
        <span className="typing-dot" />
        <span className="typing-dot" />
        <span className="typing-dot" />
      </div>
    </div>
  );
}

/** Copy text to clipboard with visual feedback */
function CopyButton({ text }) {
  const [copied, setCopied] = useState(false);
  function handleCopy() {
    navigator.clipboard?.writeText(text).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    });
  }
  return (
    <button onClick={handleCopy} title="Copy to clipboard">
      <Copy size={14} /> {copied ? "Copied!" : "Copy"}
    </button>
  );
}

export default function LegalAdvisor() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [jurisdiction, setJurisdiction] = useState("India");
  const [matterType, setMatterType] = useState("General Indian Law");
  const [sessionId, setSessionId] = useState(null);
  const [error, setError] = useState("");
  const scrollRef = useRef(null);
  const inputRef = useRef(null);

  // Auto-scroll to bottom whenever messages change
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, loading]);

  async function send() {
    const query = input.trim();
    if (!query || loading) return;
    setInput("");
    setError("");
    setMessages((m) => [...m, { role: "user", content: query }]);
    setLoading(true);

    try {
      const res = await apiLegalAdvice({
        query,
        jurisdiction,
        matter_type: matterType,
        session_id: sessionId || undefined,
      });

      // Handle Gemini error response
      if (res.error) {
        setError(res.error);
        setMessages((m) => [
          ...m,
          {
            role: "bot",
            content: `⚠️ **AI Error:** ${res.error}`,
            citations: [],
            isError: true,
          },
        ]);
      } else {
        setMessages((m) => [
          ...m,
          {
            role: "bot",
            content: res.answer,
            citations: res.citations || [],
            references: res.references || [],
            provider: res.provider,
          },
        ]);
      }

      // Persist session ID for follow-up questions
      if (res.session_id) {
        setSessionId(res.session_id);
      }
    } catch (err) {
      const msg = err?.response?.data?.error || "Service temporarily unavailable. Please try again later.";
      setError(msg);
      setMessages((m) => [
        ...m,
        {
          role: "bot",
          content: `⚠️ **Error:** ${msg}`,
          citations: [],
          isError: true,
        },
      ]);
    } finally {
      setLoading(false);
      // Refocus the input
      setTimeout(() => inputRef.current?.focus(), 100);
    }
  }

  async function clearChat() {
    if (sessionId) {
      try {
        await apiDeleteSession(sessionId);
      } catch (_) { /* best effort */ }
    }
    setMessages([]);
    setSessionId(null);
    setError("");
  }

  async function exportPdf(msg) {
    const citationText = (msg.citations || [])
      .map((c) => `- ${c.title}: ${c.description}`)
      .join("\n");
    const content = `${msg.content}\n\nLegal Citations:\n${citationText}`;
    try {
      const { blob, filename } = await apiExportPdf({
        title: "JurisAI Legal Analysis",
        content,
      });
      downloadBlob(blob, filename);
    } catch (_) {
      alert("PDF export failed. Please try again.");
    }
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      send();
    }
  }

  return (
    <div>
      <DemoBanner />
      <div className="advisor-grid">
        {/* ── Chat Panel ── */}
        <div className="chat-panel">
          <div className="chat-head">
            <div className="orb" />
            <div style={{ flex: 1 }}>
              <h2>Legal Advisor</h2>
              <p>AI-powered Indian law assistant with conversation memory</p>
            </div>
            {messages.length > 0 && (
              <button
                className="btn btn-ghost"
                style={{ gap: 6, fontSize: 13 }}
                onClick={clearChat}
                title="Clear conversation"
              >
                <Trash2 size={15} /> Clear Chat
              </button>
            )}
          </div>

          {/* Error banner */}
          {error && (
            <div
              style={{
                background: "rgba(239,68,68,0.1)",
                border: "1px solid rgba(239,68,68,0.3)",
                borderRadius: 8,
                padding: "10px 14px",
                margin: "0 0 12px 0",
                color: "#ef4444",
                fontSize: 13,
              }}
            >
              ⚠️ {error}
            </div>
          )}

          {/* Chat scroll area */}
          <div className="chat-scroll" ref={scrollRef}>
            {/* Welcome message */}
            {messages.length === 0 && (
              <div className="bubble-row">
                <div className="bubble bot">
                  <ReactMarkdown>
                    {`**Namaste! 🙏 I'm JurisAI, your Indian Law Assistant.**\n\nAsk me anything about:\n- The **Constitution of India** (Fundamental Rights, DPSPs)\n- **IPC / Bharatiya Nyaya Sanhita**\n- **CrPC / BNSS, CPC, Contract Act**\n- **Consumer Protection, IT Act, Labour Laws**\n- Rental / Employment / Business Agreements\n\nI remember our conversation — feel free to ask follow-up questions!`}
                  </ReactMarkdown>
                </div>
              </div>
            )}

            {/* Messages */}
            {messages.map((m, i) => (
              <div key={i} className={`bubble-row ${m.role === "user" ? "user" : ""}`}>
                <div className={`bubble ${m.role === "user" ? "user" : "bot"}${m.isError ? " error-bubble" : ""}`}>
                  {m.role === "user" ? (
                    m.content
                  ) : (
                    <div className="markdown-content">
                      <ReactMarkdown>{m.content}</ReactMarkdown>
                    </div>
                  )}

                  {/* Legal Citations */}
                  {m.role === "bot" && m.citations?.length > 0 && (
                    <div className="citations">
                      <div className="ctitle">
                        <BookOpen size={15} /> Legal Citations
                      </div>
                      {m.citations.map((c, idx) => (
                        <div className="citation" key={idx}>
                          <b>{c.title}</b>
                          <span>{c.description}</span>
                        </div>
                      ))}
                    </div>
                  )}

                  {/* References from Indian Kanoon */}
                  {m.role === "bot" && m.references?.length > 0 && (
                    <div className="citations" style={{ marginTop: 8 }}>
                      <div className="ctitle">
                        <FileText size={15} /> Case References
                      </div>
                      {m.references.map((r, idx) => (
                        <div className="citation" key={idx}>
                          <a href={r.link} target="_blank" rel="noopener noreferrer" style={{ color: "var(--purple)", textDecoration: "none" }}>
                            {r.title}
                          </a>
                        </div>
                      ))}
                    </div>
                  )}

                  {/* Action buttons */}
                  {m.role === "bot" && !m.isError && (
                    <div className="bubble-actions">
                      <CopyButton text={m.content} />
                      <button onClick={() => exportPdf(m)}>
                        <FileText size={14} /> Export PDF
                      </button>
                      {m.provider && (
                        <span style={{ marginLeft: "auto", fontSize: 11, opacity: 0.5 }}>
                          via {m.provider}
                        </span>
                      )}
                    </div>
                  )}
                </div>
              </div>
            ))}

            {/* Typing indicator */}
            {loading && <TypingIndicator />}
          </div>

          {/* Composer */}
          <div className="composer">
            <textarea
              ref={inputRef}
              placeholder="Ask a legal question… (Shift+Enter for new line)"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              rows={1}
              style={{
                resize: "none",
                flex: 1,
                border: "none",
                background: "transparent",
                outline: "none",
                fontSize: 14,
                lineHeight: 1.5,
                padding: "6px 0",
                fontFamily: "inherit",
              }}
            />
            <button
              className="send"
              onClick={send}
              disabled={loading || !input.trim()}
              title="Send message"
            >
              <Send size={18} />
            </button>
          </div>

          {/* Session indicator */}
          {sessionId && (
            <div style={{ fontSize: 11, color: "var(--text-muted, #999)", textAlign: "center", marginTop: 6 }}>
              Session #{sessionId} — follow-up questions use conversation context
            </div>
          )}
        </div>

        {/* ── Sidebar ── */}
        <aside>
          <div className="card context-card">
            <div className="context-label">Case Context</div>
            <div className="context-field">
              <div className="k">Jurisdiction</div>
              <input
                className="v"
                value={jurisdiction}
                onChange={(e) => setJurisdiction(e.target.value)}
                style={{ border: "none", background: "transparent", width: "100%", outline: "none" }}
              />
            </div>
            <div className="context-field">
              <div className="k">Matter Type</div>
              <select
                className="v"
                value={matterType}
                onChange={(e) => setMatterType(e.target.value)}
                style={{ border: "none", background: "transparent", width: "100%", outline: "none" }}
              >
                <option>General Indian Law</option>
                <option>Constitutional Law</option>
                <option>Criminal Law (IPC/BNS)</option>
                <option>Civil Law (CPC)</option>
                <option>Contract Law</option>
                <option>Labour Law</option>
                <option>Consumer Protection</option>
                <option>Property / Real Estate</option>
                <option>Family Law</option>
                <option>Corporate / Company Law</option>
                <option>IT / Cyber Law</option>
              </select>
            </div>

            <div className="context-label" style={{ marginTop: 18 }}>
              Quick Questions
            </div>
            {[
              "What are my Fundamental Rights under the Constitution?",
              "Is a verbal rental agreement legally valid in India?",
              "Can a post-employment non-compete clause be enforced?",
              "How do I file a consumer complaint?",
            ].map((q) => (
              <div
                key={q}
                className="doc-item"
                style={{ cursor: "pointer" }}
                onClick={() => {
                  setInput(q);
                  inputRef.current?.focus();
                }}
              >
                <div style={{ fontSize: 12, color: "var(--text-soft)" }}>{q}</div>
              </div>
            ))}
          </div>
        </aside>
      </div>

      {/* Typing animation styles injected locally */}
      <style>{`
        .typing-bubble {
          display: flex;
          align-items: center;
          gap: 6px;
          padding: 14px 18px;
        }
        .typing-dot {
          width: 8px;
          height: 8px;
          border-radius: 50%;
          background: var(--purple, #7c3aed);
          opacity: 0.4;
          animation: typingBounce 1.2s infinite;
        }
        .typing-dot:nth-child(2) { animation-delay: 0.2s; }
        .typing-dot:nth-child(3) { animation-delay: 0.4s; }
        @keyframes typingBounce {
          0%, 60%, 100% { transform: translateY(0); opacity: 0.4; }
          30% { transform: translateY(-6px); opacity: 1; }
        }
        .markdown-content h1, .markdown-content h2 { font-size: 1em; font-weight: 700; margin: 10px 0 4px; }
        .markdown-content h3 { font-size: 0.95em; font-weight: 600; margin: 8px 0 3px; }
        .markdown-content p { margin: 4px 0; line-height: 1.6; }
        .markdown-content ul, .markdown-content ol { margin: 4px 0 4px 18px; padding: 0; }
        .markdown-content li { margin-bottom: 2px; }
        .markdown-content strong { font-weight: 700; }
        .markdown-content em { font-style: italic; }
        .markdown-content code { background: rgba(124,58,237,0.1); border-radius: 3px; padding: 1px 4px; font-size: 0.9em; }
        .error-bubble { border: 1px solid rgba(239,68,68,0.3) !important; background: rgba(239,68,68,0.06) !important; }
      `}</style>
    </div>
  );
}
