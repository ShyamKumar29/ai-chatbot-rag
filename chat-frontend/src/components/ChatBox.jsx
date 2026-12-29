import React, { useState, useRef, useEffect } from "react";
import axios from "axios";
import MessageBubble from "./MessageBubble";
import "../index.css";

export default function ChatBox() {
  const [query, setQuery] = useState("");
  const [messages, setMessages] = useState([]); // each message: { role, text, sources?, websearch? }
  const endRef = useRef(null);

  // auto-scroll to bottom
  useEffect(() => endRef.current?.scrollIntoView({ behavior: "smooth" }), [messages]);

  const handleSend = async (e) => {
    e?.preventDefault();
    if (!query.trim()) return;

    // push user message
    setMessages((prev) => [...prev, { role: "user", text: query }]);
    const userQuery = query;
    setQuery("");

    try {
      // send as FormData because backend expects Form(...)
      const formData = new FormData();
      formData.append("query", userQuery);

      const token = localStorage.getItem("token");

      const res = await axios.post("http://127.0.0.1:8000/ask_question/", formData, {
        headers: {
          Authorization: `Bearer ${token}`,
          // axios will set proper multipart/form-data boundary automatically
        },
      });

      // DEBUG: inspect response structure
      console.log("ask_question response.data:", res.data);

      // Normalize sources and websearch into reply object
      const reply = {
        role: "bot",
        text: res.data.answer ?? res.data.query ?? "No answer",
        sources: Array.isArray(res.data.sources) ? res.data.sources : [],
        // websearch may be an object {query, results: [...] } — normalize to array
        websearch: (res.data.websearch && res.data.websearch.results) ? res.data.websearch.results : (Array.isArray(res.data.websearch) ? res.data.websearch : []),
      };

      setMessages((prev) => [...prev, reply]);
    } catch (err) {
      console.error("ask_question error:", err.response?.data ?? err.message);
      setMessages((prev) => [
        ...prev,
        { role: "bot", text: "⚠️ Server error, please try again.", sources: [], websearch: [] },
      ]);
    }
  };

  return (
    <div className="chat-box">
      <div className="messages-container">
        {messages.map((m, i) => (
          <MessageBubble key={i} msg={m} />
        ))}
        <div ref={endRef} />
      </div>

      <form onSubmit={handleSend} className="input-bar">
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Ask something..."
          type="text"
        />
        <button type="submit">➤</button>
      </form>
    </div>
  );
}
