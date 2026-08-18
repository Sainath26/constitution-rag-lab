import { useState, useEffect } from "react";
import ReactMarkdown from "react-markdown";

const API_URL = "http://127.0.0.1:8000";

function App() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [sessions, setSessions] = useState([]);
  const [sessionId, setSessionId] = useState(() => {
    const stored = localStorage.getItem("session_id");
    if (stored) return stored;
    const newId = crypto.randomUUID();
    localStorage.setItem("session_id", newId);
    return newId;
  });

  useEffect(() => {
    fetch(`${API_URL}/sessions`)
      .then((res) => res.json())
      .then((data) => setSessions(data.sessions));
  }, []);

  useEffect(() => {
    fetch(`${API_URL}/sessions/${sessionId}`)
      .then((res) => res.json())
      .then((data) => {
        const loaded = data.map((message) => ({
          role: message.role === "assistant" ? "bot" : "user",
          text: message.content,
        }));

        setMessages(loaded);
      })
      .catch(() => {
        setMessages([]);
      });
  }, [sessionId]);

  function newChat() {
    const newId = crypto.randomUUID();
    localStorage.setItem("session_id", newId);
    setSessionId(newId);
    setMessages([]);
  }

  function switchSession(id) {
    localStorage.setItem("session_id", id);
    setSessionId(id);
  }

  async function send() {
    const text = input.trim();
    if (!text) return;

    setMessages((m) => [...m, { role: "user", text }]);
    setInput("");
    try {
      const res = await fetch(`${API_URL}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId, message: text }),
      });
      const data = await res.json();
      setMessages((m) => [...m, { role: "bot", text: data.response }]);
      fetch(`${API_URL}/sessions`)
        .then((res) => res.json())
        .then((data) => setSessions(data.sessions));
    } catch (err) {
      setMessages((m) => [
        ...m,
        { role: "bot", text: "Error: " + err.message },
      ]);
    }
  }

  return (
    <div style={{ display: "flex", height: "100vh", fontFamily: "sans-serif" }}>
      <div
        style={{
          width: 240,
          background: "#1e1e2e",
          color: "#fff",
          display: "flex",
          flexDirection: "column",
          padding: 12,
          gap: 8,
        }}
      >
        <button
          onClick={newChat}
          style={{
            padding: 10,
            borderRadius: 8,
            border: "1px solid #555",
            background: "transparent",
            color: "#fff",
            cursor: "pointer",
            marginBottom: 8,
          }}
        >
          + New Chat
        </button>
        {sessions.map((s) => (
          <div
            key={s.session_id}
            onClick={() => switchSession(s.session_id)}
            style={{
              padding: "8px 12px",
              borderRadius: 8,
              cursor: "pointer",
              background:
                s.session_id === sessionId ? "#2563eb" : "transparent",
              fontSize: 13,
              overflow: "hidden",
              textOverflow: "ellipsis",
              whiteSpace: "nowrap",
            }}
          >
            {s.title || "Chat"}
          </div>
        ))}
      </div>

      <div
        style={{
          flex: 1,
          display: "flex",
          flexDirection: "column",
          padding: 20,
        }}
      >
        <div
          style={{
            flex: 1,
            display: "flex",
            flexDirection: "column",
            gap: 10,
            marginBottom: 16,
            overflowY: "auto",
          }}
        >
          {messages.map((m, i) => (
            <div
              key={i}
              style={{
                alignSelf: m.role === "user" ? "flex-end" : "flex-start",
                background: m.role === "user" ? "#2563eb" : "#eee",
                color: m.role === "user" ? "#fff" : "#000",
                padding: "8px 14px",
                borderRadius: 16,
                maxWidth: "75%",
              }}
            >
              <ReactMarkdown>{m.text}</ReactMarkdown>
            </div>
          ))}
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && send()}
            placeholder="Type a message..."
            style={{
              flex: 1,
              padding: 10,
              fontSize: 15,
              borderRadius: 8,
              border: "1px solid #ccc",
            }}
          />
          <button
            onClick={send}
            style={{
              padding: "0 18px",
              borderRadius: 8,
              border: "none",
              background: "#2563eb",
              color: "#fff",
              cursor: "pointer",
            }}
          >
            Send
          </button>
        </div>
      </div>
    </div>
  );
}

export default App;
