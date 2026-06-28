<<<<<<< HEAD
import { useState, useRef, useEffect, useCallback } from 'react'
import './App.css'

const API_BASE = 'http://localhost:8000/api/v1'

// Quick-access suggestion questions
const SUGGESTIONS = [
  'Apa syarat utama daftar nikah di KUA?',
  'Berapa biaya nikah di kantor KUA?',
  'Bagaimana cara daftar nikah online?',
  'Apa itu wali hakim?',
  'Berapa usia minimal untuk menikah?',
]

//  Text Formatter 
// Parse **bold** text into <strong> elements
function parseInline(text) {
  const parts = text.split(/(\*\*.*?\*\*)/g)
  return parts.map((part, i) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return <strong key={i}>{part.slice(2, -2)}</strong>
    }
    return part
  })
=======
import { useState, useRef, useEffect } from "react";
import "./App.css";

const API_BASE = "http://localhost:8000/api/v1";

// Quick-access suggestion questions
const SUGGESTIONS = [
  "Apa syarat utama daftar nikah di KUA?",
  "Berapa biaya nikah di kantor KUA?",
  "Bagaimana cara daftar nikah online?",
  "Apa itu wali hakim?",
  "Berapa usia minimal untuk menikah?",
];

//  Text Formatter
// Parse **bold** text into <strong> elements
function parseInline(text) {
  const parts = text.split(/(\*\*.*?\*\*)/g);
  return parts.map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      return <strong key={i}>{part.slice(2, -2)}</strong>;
    }
    return part;
  });
>>>>>>> e36d8cf8a36bfdbe6d5105f6dd2b8c8b6fa27291
}

// Strip common filler phrases the LLM might still append
const FILLER_PATTERNS = [
  /^semoga (membantu|bermanfaat).*/i,
  /^jika ada pertanyaan.*/i,
  /^demikian informasi.*/i,
  /^terima kasih.*/i,
  /^salam[,.]?.*/i,
  /^wassalam.*/i,
<<<<<<< HEAD
]
function isFiller(line) {
  return FILLER_PATTERNS.some(p => p.test(line.trim()))
}

// Detect bullet: "- ", "+ ", "• ", "* "
const isBullet   = (s) => /^[-+•*]\s/.test(s)
// Detect numbered: "1. " "2) "
const isNumbered = (s) => /^\d+[.)]\s/.test(s)
// Detect blockquote: "> "
const isQuote    = (s) => /^>\s?/.test(s)
// Detect heading: line that is all bold **...**
const isHeading  = (s) => /^\*\*[^*]+\*\*:?$/.test(s)

// Convert plain LLM text → structured React elements
function renderText(text) {
  const lines = text.split('\n')
  const elements = []
  let i = 0

  while (i < lines.length) {
    const line = lines[i].trim()

    // Skip empty lines
    if (!line) { i++; continue }

    // Skip filler phrases
    if (isFiller(line)) { i++; continue }

    // Heading line (e.g. "**Syarat utama:**")
    if (isHeading(line)) {
      const label = line.replace(/\*\*/g, '').replace(/:$/, '')
      elements.push(
        <p key={elements.length} className="msg-heading">{label}</p>
      )
      i++
      continue
=======
];
function isFiller(line) {
  return FILLER_PATTERNS.some((p) => p.test(line.trim()));
}

// Detect bullet: "- ", "+ ", "• ", "* "
const isBullet = (s) => /^[-+•*]\s/.test(s);
// Detect numbered: "1. " "2) "
const isNumbered = (s) => /^\d+[.)]\s/.test(s);
// Detect blockquote: "> "
const isQuote = (s) => /^>\s?/.test(s);
// Detect heading: line that is all bold **...**
const isHeading = (s) => /^\*\*[^*]+\*\*:?$/.test(s);

// Convert plain LLM text → structured React elements
function renderText(text) {
  const lines = text.split("\n");
  const elements = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i].trim();

    // Skip empty lines
    if (!line) {
      i++;
      continue;
    }

    // Skip filler phrases
    if (isFiller(line)) {
      i++;
      continue;
    }

    // Heading line (e.g. "**Syarat utama:**")
    if (isHeading(line)) {
      const label = line.replace(/\*\*/g, "").replace(/:$/, "");
      elements.push(
        <p key={elements.length} className="msg-heading">
          {label}
        </p>,
      );
      i++;
      continue;
>>>>>>> e36d8cf8a36bfdbe6d5105f6dd2b8c8b6fa27291
    }

    // Blockquote "> " — strip marker and render as paragraph
    if (isQuote(line)) {
<<<<<<< HEAD
      const quoteLines = []
      while (i < lines.length && (isQuote(lines[i].trim()) || !lines[i].trim())) {
        const l = lines[i].trim()
        if (l) quoteLines.push(l.replace(/^>\s?/, ''))
        i++
=======
      const quoteLines = [];
      while (
        i < lines.length &&
        (isQuote(lines[i].trim()) || !lines[i].trim())
      ) {
        const l = lines[i].trim();
        if (l) quoteLines.push(l.replace(/^>\s?/, ""));
        i++;
>>>>>>> e36d8cf8a36bfdbe6d5105f6dd2b8c8b6fa27291
      }
      // Recursively render quote content
      elements.push(
        <div key={elements.length} className="msg-quote">
<<<<<<< HEAD
          {renderText(quoteLines.join('\n'))}
        </div>
      )
      continue
=======
          {renderText(quoteLines.join("\n"))}
        </div>,
      );
      continue;
>>>>>>> e36d8cf8a36bfdbe6d5105f6dd2b8c8b6fa27291
    }

    // Numbered list: "1. " "2) "
    if (isNumbered(line)) {
<<<<<<< HEAD
      const items = []
      while (i < lines.length && isNumbered(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+[.)]\s+/, ''))
        i++
=======
      const items = [];
      while (i < lines.length && isNumbered(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+[.)]\s+/, ""));
        i++;
>>>>>>> e36d8cf8a36bfdbe6d5105f6dd2b8c8b6fa27291
      }
      elements.push(
        <ol key={elements.length} className="msg-ol">
          {items.map((item, j) => (
            <li key={j}>{parseInline(item)}</li>
          ))}
<<<<<<< HEAD
        </ol>
      )
      continue
=======
        </ol>,
      );
      continue;
>>>>>>> e36d8cf8a36bfdbe6d5105f6dd2b8c8b6fa27291
    }

    // Bullet list: "- " "+ " "• " "* "
    if (isBullet(line)) {
<<<<<<< HEAD
      const items = []
      while (i < lines.length && isBullet(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-+•*]\s+/, ''))
        i++
=======
      const items = [];
      while (i < lines.length && isBullet(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-+•*]\s+/, ""));
        i++;
>>>>>>> e36d8cf8a36bfdbe6d5105f6dd2b8c8b6fa27291
      }
      elements.push(
        <ul key={elements.length} className="msg-ul">
          {items.map((item, j) => (
            <li key={j}>{parseInline(item)}</li>
          ))}
<<<<<<< HEAD
        </ul>
      )
      continue
=======
        </ul>,
      );
      continue;
>>>>>>> e36d8cf8a36bfdbe6d5105f6dd2b8c8b6fa27291
    }

    // Regular paragraph
    elements.push(
<<<<<<< HEAD
      <p key={elements.length} className="msg-p">{parseInline(line)}</p>
    )
    i++
  }

  return elements.length > 0 ? elements : <p className="msg-p">{text}</p>
}

//  Typewriter Hook 
// Reveals text word-by-word at the given speed (ms per word)
function useTypewriter(fullText, speed = 30, enabled = true) {
  const [displayed, setDisplayed] = useState(enabled ? '' : fullText)
  const [done, setDone]           = useState(!enabled)

  useEffect(() => {
    if (!enabled) {
      setDisplayed(fullText)
      setDone(true)
      return
    }
    setDisplayed('')
    setDone(false)
    const words = fullText.split(' ')
    let idx = 0
    const id = setInterval(() => {
      idx++
      setDisplayed(words.slice(0, idx).join(' '))
      if (idx >= words.length) { clearInterval(id); setDone(true) }
    }, speed)
    return () => clearInterval(id)
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fullText, enabled])

  return { displayed, done }
}

// Typing Indicator 
function TypingDots() {
  return (
    <div className="typing-dots" aria-label="Sedang mengetik...">
      <span /><span /><span />
    </div>
  )
}


function Message({ msg, isTyping = false, onTypingDone }) {
  const isUser = msg.role === 'user'
=======
      <p key={elements.length} className="msg-p">
        {parseInline(line)}
      </p>,
    );
    i++;
  }

  return elements.length > 0 ? elements : <p className="msg-p">{text}</p>;
}

//  Typewriter Hook
// Reveals text word-by-word at the given speed (ms per word)
function useTypewriter(fullText, speed = 30, enabled = true) {
  const [displayed, setDisplayed] = useState(enabled ? "" : fullText);
  const [done, setDone] = useState(!enabled);

  useEffect(() => {
    if (!enabled) {
      return;
    }
    const resetId = setTimeout(() => {
      setDisplayed("");
      setDone(false);
    }, 0);
    const words = fullText.split(" ");
    let idx = 0;
    const id = setInterval(() => {
      idx++;
      setDisplayed(words.slice(0, idx).join(" "));
      if (idx >= words.length) {
        clearInterval(id);
        setDone(true);
      }
    }, speed);
    return () => {
      clearTimeout(resetId);
      clearInterval(id);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fullText, enabled]);

  return { displayed, done };
}

// Typing Indicator
function TypingDots() {
  return (
    <div className="typing-dots" aria-label="Sedang mengetik...">
      <span />
      <span />
      <span />
    </div>
  );
}

function Message({ msg, isTyping = false, onTypingDone }) {
  const isUser = msg.role === "user";
>>>>>>> e36d8cf8a36bfdbe6d5105f6dd2b8c8b6fa27291

  // Typewriter: only for bot messages with isTyping=true
  const { displayed, done } = useTypewriter(
    msg.content,
<<<<<<< HEAD
    30,           // ms per word — tweak here for speed (lower = faster)
    isTyping && !isUser
  )

  // Notify parent when typing finishes
  useEffect(() => {
    if (done && isTyping && onTypingDone) onTypingDone()
  }, [done, isTyping, onTypingDone])

  const shownText = (!isUser && isTyping) ? displayed : msg.content

  return (
    <div className={`message-row ${isUser ? 'user' : 'bot'}`}>
      {!isUser && (
        <div className="avatar bot-avatar" aria-hidden="true">🕌</div>
      )}
      <div className={`bubble ${isUser ? 'bubble-user' : 'bubble-bot'}`}>
        {/* User messages: plain text. Bot messages: formatted */}
        {isUser
          ? <p className="msg-p">{msg.content}</p>
          : <div className="msg-body">{renderText(shownText)}</div>
        }
=======
    30, // ms per word — tweak here for speed (lower = faster)
    isTyping && !isUser,
  );

  // Notify parent when typing finishes
  useEffect(() => {
    if (done && isTyping && onTypingDone) onTypingDone();
  }, [done, isTyping, onTypingDone]);

  const shownText = !isUser && isTyping ? displayed : msg.content;

  return (
    <div className={`message-row ${isUser ? "user" : "bot"}`}>
      {!isUser && (
        <div className="avatar bot-avatar" aria-hidden="true">
          🕌
        </div>
      )}
      <div className={`bubble ${isUser ? "bubble-user" : "bubble-bot"}`}>
        {/* User messages: plain text. Bot messages: formatted */}
        {isUser ? (
          <p className="msg-p">{msg.content}</p>
        ) : (
          <div className="msg-body">{renderText(shownText)}</div>
        )}
>>>>>>> e36d8cf8a36bfdbe6d5105f6dd2b8c8b6fa27291
        {/* Sources fade in only after typing is done */}
        {/* {!isUser && msg.sources && msg.sources.length > 0 && done && (
          <details className="sources-detail">
            <summary>📚 {msg.sources.length} sumber referensi</summary>
            <ul className="sources-list">
              {msg.sources.map((s, i) => (
                <li key={i}>
                  <span className="source-badge">{s.kategori}</span>
                  <span className="source-q">{s.pertanyaan}</span>
                </li>
              ))}
            </ul>
          </details>
        )} */}
      </div>
      {isUser && (
<<<<<<< HEAD
        <div className="avatar user-avatar" aria-hidden="true">👤</div>
      )}
    </div>
  )
}


function App() {
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      content:
        'Halo! Aku Avi 👋, asisten virtual KUA yang siap bantu kamu seputar info pernikahan, syarat-syarat, prosedur, sampai administrasi KUA. Mau tanya apa nih? 😊',
      sources: [],
    },
  ])
  const [input, setInput] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState(null)
  const [chatHistory, setChatHistory] = useState([])
  const [backendStatus, setBackendStatus] = useState('checking')
  const [typingIdx, setTypingIdx] = useState(null)   // index of message currently being typed

  const messagesEndRef = useRef(null)
  const inputRef = useRef(null)

  // Auto-scroll to bottom
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, isLoading])
=======
        <div className="avatar user-avatar" aria-hidden="true">
          👤
        </div>
      )}
    </div>
  );
}

function App() {
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content:
        "Halo, saya Avi. Saya bantu menjelaskan syarat nikah, biaya, jadwal, dan alur administrasi KUA dengan cara yang singkat dan jelas.",
      sources: [],
    },
  ]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [chatHistory, setChatHistory] = useState([]);
  const [backendStatus, setBackendStatus] = useState("checking");
  const [typingIdx, setTypingIdx] = useState(null); // index of message currently being typed

  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  // Auto-scroll to bottom
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);
>>>>>>> e36d8cf8a36bfdbe6d5105f6dd2b8c8b6fa27291

  // Check backend health on mount
  useEffect(() => {
    fetch(`${API_BASE}/health`)
<<<<<<< HEAD
      .then(res => res.json())
      .then(data => {
        if (data.status === 'ok') setBackendStatus('ok')
        else setBackendStatus('error')
      })
      .catch(() => setBackendStatus('error'))
  }, [])

  const sendMessage = async (text) => {
    const userText = (text || input).trim()
    if (!userText || isLoading) return

    setInput('')
    setError(null)

    const userMsg = { role: 'user', content: userText }
    setMessages(prev => [...prev, userMsg])
    setIsLoading(true)

    try {
      const res = await fetch(`${API_BASE}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
=======
      .then((res) => res.json())
      .then((data) => {
        if (data.status === "ok") setBackendStatus("ok");
        else setBackendStatus("error");
      })
      .catch(() => setBackendStatus("error"));
  }, []);

  const sendMessage = async (text) => {
    const userText = (text || input).trim();
    if (!userText || isLoading) return;

    setInput("");
    setError(null);

    const userMsg = { role: "user", content: userText };
    setMessages((prev) => [...prev, userMsg]);
    setIsLoading(true);

    try {
      const res = await fetch(`${API_BASE}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
>>>>>>> e36d8cf8a36bfdbe6d5105f6dd2b8c8b6fa27291
        body: JSON.stringify({
          message: userText,
          chat_history: chatHistory,
        }),
<<<<<<< HEAD
      })

      if (!res.ok) {
        const errData = await res.json()
        throw new Error(errData.detail || 'Terjadi kesalahan pada server.')
      }

      const data = await res.json()

      const botMsg = {
        role: 'assistant',
        content: data.answer,
        sources: data.sources || [],
      }

      setMessages(prev => {
        const next = [...prev, botMsg]
        setTypingIdx(next.length - 1)   // trigger typewriter on this message
        return next
      })
      setChatHistory(data.chat_history || [])
    } catch (err) {
      setError(err.message || 'Gagal terhubung ke server. Pastikan backend sudah berjalan.')
      // Remove optimistic user message on error
      setMessages(prev => prev.filter(m => m !== userMsg))
      setMessages(prev => [...prev, userMsg]) // re-add it
    } finally {
      setIsLoading(false)
      inputRef.current?.focus()
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage()
    }
  }
=======
      });

      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || "Terjadi kesalahan pada server.");
      }

      const data = await res.json();

      const botMsg = {
        role: "assistant",
        content: data.answer,
        sources: data.sources || [],
      };

      setMessages((prev) => {
        const next = [...prev, botMsg];
        setTypingIdx(next.length - 1); // trigger typewriter on this message
        return next;
      });
      setChatHistory(data.chat_history || []);
    } catch (err) {
      setError(
        err.message ||
          "Gagal terhubung ke server. Pastikan backend sudah berjalan.",
      );
      // Remove optimistic user message on error
      setMessages((prev) => prev.filter((m) => m !== userMsg));
      setMessages((prev) => [...prev, userMsg]); // re-add it
    } finally {
      setIsLoading(false);
      inputRef.current?.focus();
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };
>>>>>>> e36d8cf8a36bfdbe6d5105f6dd2b8c8b6fa27291

  const clearChat = () => {
    setMessages([
      {
<<<<<<< HEAD
        role: 'assistant',
        content: 'Percakapan direset. Halo lagi! Ada yang bisa Avi bantu? 😊',
        sources: [],
      },
    ])
    setChatHistory([])
    setError(null)
  }

  return (
    <div className="app-wrapper">
      {/* Header */}
      <header className="chat-header">
        <div className="header-left">
          <div className="header-icon">🕌</div>
          <div className="header-info">
            <h1>Avi ChatBot</h1>
            <p className="header-subtitle">Informasi Pernikahan & Administrasi</p>
          </div>
        </div>
        <div className="header-right">
          <div className={`status-dot ${backendStatus}`} title={`Backend: ${backendStatus}`} />
          <button
            id="clear-chat-btn"
            className="clear-btn"
            onClick={clearChat}
            title="Mulai percakapan baru"
          >
            🔄 Reset
          </button>
        </div>
      </header>

      {/* Chat area */}
      <main className="chat-main">
        <div className="messages-container">
          {messages.map((msg, idx) => (
            <Message
              key={idx}
              msg={msg}
              isTyping={idx === typingIdx}
              onTypingDone={() => setTypingIdx(null)}
            />
          ))}
          {isLoading && (
            <div className="message-row bot">
              <div className="avatar bot-avatar">🕌</div>
              <div className="bubble bubble-bot">
                <TypingDots />
              </div>
            </div>
          )}
          {error && (
            <div className="error-banner">
              ⚠️ {error}
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Suggestion chips */}
        {messages.length <= 1 && (
          <div className="suggestions">
            <p className="suggestions-label">💡 Pertanyaan populer:</p>
            <div className="chips-row">
              {SUGGESTIONS.map((s, i) => (
                <button
                  key={i}
                  id={`suggestion-${i}`}
                  className="chip"
                  onClick={() => sendMessage(s)}
                  disabled={isLoading}
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}
      </main>

      {/* Input area */}
      <footer className="chat-footer">
        <div className="input-wrapper">
          <textarea
            ref={inputRef}
            id="chat-input"
            className="chat-input"
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ketik pertanyaan Anda... (Enter untuk kirim)"
            rows={1}
            disabled={isLoading}
            aria-label="Kotak pesan"
          />
          <button
            id="send-btn"
            className={`send-btn ${isLoading ? 'loading' : ''}`}
            onClick={() => sendMessage()}
            disabled={isLoading || !input.trim()}
            aria-label="Kirim pesan"
          >
            {isLoading ? '⏳' : '➤'}
          </button>
        </div>
        <p className="footer-note">
        </p>
      </footer>
    </div>
  )
}

export default App
=======
        role: "assistant",
        content:
          "Percakapan direset, Silahkan ajukan pertanyaan seputar pernikahan dan KUA. Saya akan menjawab dengan informasi yang singkat dan jelas.",
        sources: [],
      },
    ]);
    setChatHistory([]);
    setError(null);
  };

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand-mark">
          <span className="brand-mark-icon">☘</span>
          <span className="brand-mark-text">Asisten Virtual Kemenag</span>
        </div>
        <div className="topbar-avatar" aria-hidden="true" />
      </header>

      <main className="dashboard">
        <aside className="sidebar">
          <section className="prompt-rail">
            <p className="rail-kicker">Contoh Pertanyaan</p>
            <h1>Klik pertanyaan untuk mulai bertanya</h1>

            <div className="prompt-list" aria-label="Pertanyaan populer">
              {SUGGESTIONS.slice(0, 4).map((s, i) => (
                <button
                  key={i}
                  id={`suggestion-${i}`}
                  className="prompt-card"
                  onClick={() => sendMessage(s)}
                  disabled={isLoading}
                >
                  <span>{s}</span>
                  <span className="prompt-arrow" aria-hidden="true">
                    →
                  </span>
                </button>
              ))}
            </div>
          </section>

          <section className="side-note">
            <p className="side-note-quote">
              "Kemenag berkomitmen melayani perjalanan ibadah dan kehidupan
              berkeluarga Anda dengan penuh amanah."
            </p>
            <div className="side-note-footer">
              <span className="side-note-badge">✦</span>
              <span className="side-note-label">
                Official Kemenag Assistant
              </span>
            </div>
          </section>
        </aside>

        <section className="chat-card">
          <header className="chat-header">
            <div className="header-left">
              <div className="header-icon">💬</div>
              <div className="header-info">
                <h2>Asisten Virtual Kemenag</h2>
                <p className="header-subtitle">
                  Menemani Perjalanan Pernikahan Anda
                </p>
              </div>
            </div>
            <div className="header-right">
              <div
                className={`status-chip ${backendStatus}`}
                title={`Backend: ${backendStatus}`}
              >
                <span className={`status-dot ${backendStatus}`} />
                <span>
                  {backendStatus === "ok"
                    ? "Online"
                    : backendStatus === "checking"
                      ? "Checking"
                      : "Offline"}
                </span>
              </div>
              <button
                id="clear-chat-btn"
                className="clear-btn"
                onClick={clearChat}
                title="Mulai percakapan baru"
              >
                Reset
              </button>
            </div>
          </header>

          <div className="chat-main">
            <div className="messages-container">
              {messages.map((msg, idx) => (
                <Message
                  key={idx}
                  msg={msg}
                  isTyping={idx === typingIdx}
                  onTypingDone={() => setTypingIdx(null)}
                />
              ))}
              {isLoading && (
                <div className="message-row bot">
                  <div className="avatar bot-avatar">☘</div>
                  <div className="bubble bubble-bot">
                    <TypingDots />
                  </div>
                </div>
              )}
              {error && <div className="error-banner">⚠ {error}</div>}
              <div ref={messagesEndRef} />
            </div>

            <footer className="chat-footer">
              <div className="input-wrapper">
                <span className="input-icon" aria-hidden="true">
                  📎
                </span>
                <textarea
                  ref={inputRef}
                  id="chat-input"
                  className="chat-input"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder="Tanyakan sesuatu pada Avi..."
                  rows={1}
                  disabled={isLoading}
                  aria-label="Kotak pesan"
                />
                <span className="input-icon muted" aria-hidden="true">
                  🎤
                </span>
                <button
                  id="send-btn"
                  className={`send-btn ${isLoading ? "loading" : ""}`}
                  onClick={() => sendMessage()}
                  disabled={isLoading || !input.trim()}
                  aria-label="Kirim pesan"
                >
                  {isLoading ? "⏳" : "➤"}
                </button>
              </div>
            </footer>
          </div>
        </section>
      </main>
    </div>
  );
}

export default App;
>>>>>>> e36d8cf8a36bfdbe6d5105f6dd2b8c8b6fa27291
