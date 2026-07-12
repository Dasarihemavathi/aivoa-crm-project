import { useState, useRef, useEffect } from "react";
import { useSelector, useDispatch } from "react-redux";
import { sendChatMessage } from "../store/chatSlice";

export default function ChatAssistant() {
  const dispatch = useDispatch();
  const { messages, threadId, status } = useSelector((s) => s.chat);
  const selectedHcpId = useSelector((s) => s.hcps.selectedHcpId);
  const [draft, setDraft] = useState("");
  const scrollRef = useRef(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  const handleSend = (e) => {
    e.preventDefault();
    const text = draft.trim();
    if (!text || status === "loading") return;
    dispatch(sendChatMessage({ message: text, hcpId: selectedHcpId, threadId }));
    setDraft("");
  };

  return (
    <div className="card chat-panel">
      <div className="card-header">
        <span>AI Assistant</span>
        <span style={{ fontWeight: 400, fontSize: 12, color: "var(--color-text-muted)" }}>
          Log interaction via chat
        </span>
      </div>

      <div className="chat-messages" ref={scrollRef}>
        {messages.length === 0 && (
          <div className="empty-hint">
            Try: "Met Dr. Sharma, discussed OncoBoost efficacy, positive sentiment,
            shared the Phase III brochure" — or ask "what should I follow up on?"
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`chat-bubble ${m.role}`}>
            {m.text}
            {m.role === "agent" && m.toolCalls?.length > 0 && (
              <div>
                {m.toolCalls.map((t, j) => (
                  <span key={j} className="tool-tag">{t}</span>
                ))}
              </div>
            )}
          </div>
        ))}
        {status === "loading" && (
          <div className="chat-bubble agent">Thinking…</div>
        )}
      </div>

      <form className="chat-input-row" onSubmit={handleSend}>
        <input
          placeholder="Describe interaction, or ask for help…"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
        />
        <button type="submit" className="btn btn-primary" disabled={!selectedHcpId}>
          Log
        </button>
      </form>
    </div>
  );
}
