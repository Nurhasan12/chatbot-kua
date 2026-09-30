import { useEffect } from "react";
import useTypewriter from "../hooks/useTypewriter";
import { renderText } from "../utils/textFormatter";

export default function Message({ msg, isTyping = false, onTypingDone }) {
  const isUser = msg.role === "user";

  // Typewriter: only for bot messages with isTyping=true
  const { displayed, done } = useTypewriter(
    msg.content,
    30, // ms per word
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
        {isUser ? (
          <p className="msg-p">{msg.content}</p>
        ) : (
          <div className="msg-body">{renderText(shownText)}</div>
        )}
        
        {/* Render references/sources when bot typing completes */}
        {/* {!isUser && msg.sources && msg.sources.length > 0 && done && (
          <details className="sources-detail">
            <summary>📚 {msg.sources.length} referensi jawaban</summary>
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
        <div className="avatar user-avatar" aria-hidden="true">
          👤
        </div>
      )}
    </div>
  );
}
