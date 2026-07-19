/* eslint-disable react-hooks/set-state-in-effect */
import { useState, useEffect, useRef } from "react";
import { API_BASE, SUGGESTIONS } from "../config";
import Message from "../components/Message";
import TypingDots from "../components/TypingDots";

export default function Chatbot({ token, username, onLogout }) {
  // --- User Chat Flow States ---
  const [sessions, setSessions] = useState([]);
  const [activeSessionId, setActiveSessionId] = useState("");
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [typingIdx, setTypingIdx] = useState(null);
  const [backendStatus, setBackendStatus] = useState("checking");
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);

  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  // Handle API unauthorized errors
  const handleApiError = (response) => {
    if (response.status === 401) {
      onLogout();
      return true;
    }
    return false;
  };

  // ─── Chat Session API Handlers ──────────────────────────────────────────────
  const fetchChatSessions = async () => {
    try {
      const res = await fetch(`${API_BASE}/chat/sessions`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (handleApiError(res)) return;
      
      const data = await res.json();
      setSessions(data);
      
      if (data.length > 0) {
        // Load latest session
        const latestSessionId = data[0].id;
        setActiveSessionId(latestSessionId);
        fetchSessionMessages(latestSessionId);
      } else {
        // Auto-create initial session if none exist
        createNewSession();
      }
    } catch (err) {
      console.error(err);
      setError("Gagal mengambil riwayat obrolan.");
    }
  };

  const fetchSessionMessages = async (sessionId) => {
    setIsLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE}/chat/sessions/${sessionId}/messages`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (handleApiError(res)) return;
      
      const data = await res.json();
      setMessages(data);
    } catch (err) {
      console.error(err);
      setError("Gagal mengambil pesan untuk sesi ini.");
    } finally {
      setIsLoading(false);
    }
  };

  const createNewSession = async () => {
    setIsLoading(true);
    try {
      const res = await fetch(`${API_BASE}/chat/sessions`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Authorization": `Bearer ${token}`
        },
        body: JSON.stringify({ title: "Percakapan Baru" })
      });
      if (handleApiError(res)) return;
      
      const newSession = await res.json();
      setSessions((prev) => [newSession, ...prev]);
      setActiveSessionId(newSession.id);
      
      // Seed initial welcoming message locally to avoid extra loading time
      setMessages([
        {
          role: "assistant",
          content: `Halo ${username}, saya Saka. Ada yang bisa saya bantu hari ini?`,
          sources: []
        }
      ]);
    } catch (err) {
      console.error(err);
      setError("Gagal membuat sesi baru.");
    } finally {
      setIsLoading(false);
    }
  };

  const handleDeleteSession = async (sessionId, e) => {
    e.stopPropagation(); // Avoid selecting deleted session
    if (!window.confirm("Hapus percakapan ini?")) return;
    
    try {
      const res = await fetch(`${API_BASE}/chat/sessions/${sessionId}`, {
        method: "DELETE",
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (handleApiError(res)) return;
      
      // Update local state
      const updatedSessions = sessions.filter((s) => s.id !== sessionId);
      setSessions(updatedSessions);
      
      // If we deleted the active session, switch to another
      if (activeSessionId === sessionId) {
        if (updatedSessions.length > 0) {
          const nextSessionId = updatedSessions[0].id;
          setActiveSessionId(nextSessionId);
          fetchSessionMessages(nextSessionId);
        } else {
          // If no sessions left, create one
          createNewSession();
        }
      }
    } catch (err) {
      console.error(err);
      setError("Gagal menghapus percakapan.");
    }
  };

  const selectSession = (sessionId) => {
    if (activeSessionId === sessionId) return;
    setActiveSessionId(sessionId);
    setTypingIdx(null);
    fetchSessionMessages(sessionId);
  };

  // ─── Chat Message Sending ──────────────────────────────────────────────────
  const sendMessage = async (text) => {
    const userText = (text || input).trim();
    if (!userText || isLoading || !activeSessionId) return;

    setInput("");
    setError(null);

    const userMsg = { role: "user", content: userText };
    setMessages((prev) => [...prev, userMsg]);
    setIsLoading(true);

    try {
      const res = await fetch(`${API_BASE}/chat/sessions/${activeSessionId}/messages`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Authorization": `Bearer ${token}`
        },
        body: JSON.stringify({ message: userText }),
      });

      if (handleApiError(res)) return;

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
        setTypingIdx(next.length - 1); // Trigger typewriter
        return next;
      });
      
      // Dynamically rename session if the title is still "Percakapan Baru"
      const activeSession = sessions.find(s => s.id === activeSessionId);
      if (activeSession && activeSession.title === "Percakapan Baru") {
        setSessions(prev => 
          prev.map(s => s.id === activeSessionId ? { ...s, title: userText.substring(0, 24) + (userText.length > 24 ? "..." : "") } : s)
        );
      }
    } catch (err) {
      setError(err.message || "Gagal terhubung ke server.");
      setMessages((prev) => prev.filter((m) => m !== userMsg));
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

  // --- Effects (Placed at the bottom for lexical ordering) ---

  // Check health and load statistics or chat sessions on mount
  useEffect(() => {
    // Check backend health
    fetch(`${API_BASE}/health`)
      .then((res) => res.json())
      .then((data) => {
        if (data.status === "ok") setBackendStatus("ok");
        else setBackendStatus("error");
      })
      .catch(() => setBackendStatus("error"));
  }, []);

  // Fetch view-specific data when logged in
  useEffect(() => {
    if (token) {
      fetchChatSessions();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  // Auto scroll in chat
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  return (
    <div className="app-shell-modern">
      {/* Mobile Drawer Overlay background */}
      {isSidebarOpen && (
        <div 
          className="sidebar-overlay-bg" 
          onClick={() => setIsSidebarOpen(false)}
        />
      )}

      <main className="dashboard-modern">
        {/* Left Sidebar */}
        <aside className={`sidebar-modern ${isSidebarOpen ? "open" : ""}`}>
          <div className="sidebar-brand-container">
            <div className="brand-mark-modern">
              <span className="brand-mark-icon-modern">☘</span>
              <span className="brand-mark-text-modern">SiNikah</span>
            </div>
            <button 
              className="sidebar-close-btn-modern" 
              onClick={() => setIsSidebarOpen(false)} 
              title="Tutup Menu"
            >
              ✕
            </button>
          </div>

          <div className="new-chat-button-container-modern">
            <button 
              className="new-chat-btn-modern" 
              onClick={() => { createNewSession(); setIsSidebarOpen(false); }} 
              disabled={isLoading}
            >
              ➕ Percakapan Baru
            </button>
          </div>

          {/* Persistent Sessions History */}
          <section className="session-rail-modern">
            <p className="session-rail-title-modern">Daftar Obrolan Anda</p>
            <div className="session-list-modern">
              {sessions.length > 0 ? (
                sessions.map((s) => (
                  <button
                    key={s.id}
                    className={`session-item-modern ${activeSessionId === s.id ? "active" : ""}`}
                    onClick={() => { selectSession(s.id); setIsSidebarOpen(false); }}
                    disabled={isLoading}
                  >
                    <div className="session-info-modern">
                      <span className="session-title-modern">{s.title}</span>
                      <span className="session-date-modern">
                        {new Date(s.created_at).toLocaleDateString("id-ID", { hour: "2-digit", minute: "2-digit" })}
                      </span>
                    </div>
                    <button
                      className="session-delete-btn-modern"
                      onClick={(e) => handleDeleteSession(s.id, e)}
                      title="Hapus obrolan"
                    >
                      🗑️
                    </button>
                  </button>
                ))
              ) : (
                <p className="side-note-quote-modern" style={{ fontSize: "0.8rem", textAlign: "center" }}>
                  Belum ada percakapan.
                </p>
              )}
            </div>
          </section>

          <div className="sidebar-footer-modern">
            <div className="user-profile-modern">
              <div className="avatar-user-sidebar">👤</div>
              <div className="user-profile-info-modern">
                <span className="user-profile-name-modern"><strong>{username}</strong></span>
              </div>
            </div>
            <button className="logout-btn-modern" onClick={onLogout} title="Log Out / Keluar">
              🚪 Keluar
            </button>
          </div>
        </aside>

        {/* Right Chat Panel */}
        <section className="chat-card-modern">
          <header className="chat-header-modern">
            <div className="header-left-modern">
              <button 
                className="hamburger-btn-modern" 
                onClick={() => setIsSidebarOpen(true)} 
                title="Buka Menu"
              >
                ☰
              </button>
              <div className="header-icon-modern">🕌</div>
              <div className="header-info-modern">
                <h2>Asisten KUA (SaKa)</h2>
                <p className="header-subtitle-modern">
                  Menemani Perjalanan Pernikahan Anda
                </p>
              </div>
            </div>
            <div className="header-right-modern">
              <div
                className={`status-chip-modern ${backendStatus}`}
                title={`Backend: ${backendStatus}`}
              >
                <span className={`status-dot-modern ${backendStatus}`} />
                <span>
                  {backendStatus === "ok"
                    ? "Online"
                    : backendStatus === "checking"
                      ? "Checking"
                      : "Offline"}
                </span>
              </div>
            </div>
          </header>

          <div className="chat-main-modern">
            <div className="messages-container-scroll-modern">
              <div className="messages-wrapper-centered-modern">
                {messages.map((msg, idx) => (
                  <Message
                    key={idx}
                    msg={msg}
                    isTyping={idx === typingIdx}
                    onTypingDone={() => setTypingIdx(null)}
                  />
                ))}
                {isLoading && messages.length > 0 && messages[messages.length - 1].role === "user" && (
                  <div className="message-row bot">
                    <div className="avatar bot-avatar">🕌</div>
                    <div className="bubble bubble-bot">
                      <TypingDots />
                    </div>
                  </div>
                )}
                {error && <div className="error-banner">⚠ {error}</div>}
                <div ref={messagesEndRef} />
              </div>
            </div>

            <div className="chat-footer-wrapper-modern">
              {/* suggestions list - horizontal scroll chips */}
              {messages.length <= 1 && (
                <div className="suggestions-chips-container-modern">
                  <div className="suggestions-scroll-modern">
                    {SUGGESTIONS.map((s, i) => (
                      <button
                        key={i}
                        className="suggestion-chip-modern"
                        onClick={() => sendMessage(s)}
                        disabled={isLoading}
                      >
                        <span>{s}</span>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              <footer className="chat-footer-modern-input-row">
                <div className="input-wrapper-modern">
                  <textarea
                    ref={inputRef}
                    id="chat-input"
                    className="chat-input"
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    onKeyDown={handleKeyDown}
                    placeholder="Tanyakan sesuatu pada SaKa..."
                    rows={1}
                    disabled={isLoading}
                    aria-label="Kotak pesan"
                  />
                  <button
                    id="send-btn"
                    className={`send-btn-modern ${isLoading ? "loading" : ""}`}
                    onClick={() => sendMessage()}
                    disabled={isLoading || !input.trim()}
                    aria-label="Kirim pesan"
                  >
                    {isLoading ? "⏳" : "➤"}
                  </button>
                </div>
              </footer>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
