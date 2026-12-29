import React from "react";
import "../index.css";

export default function MessageBubble({ msg }) {
  if (!msg) return null;

  // user bubble
  if (msg.role === "user") {
    return (
      <div className="message user">
        <div className="bubble">{msg.text}</div>
      </div>
    );
  }

  // bot bubble: show answer + internal sources + web search links (clickable site name)
  const sources = Array.isArray(msg.sources) ? msg.sources : [];
  const web = Array.isArray(msg.websearch) ? msg.websearch : [];

  return (
    <div className="message bot">
      <div className="bubble">
        {/* answer / main text */}
        <div className="bot-answer">{msg.text}</div>

        {/* internal FAISS sources (strings) */}
        {sources.length > 0 && (
          <div className="sources-section">
            <div className="sources-title">Internal sources</div>
            <ul className="sources-list">
              {sources.map((s, idx) => (
                <li key={idx} className="source-item">
                  {s}
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* websearch results: clickable site name only */}
        {web.length > 0 && (
          <div className="websearch-section">
            <div className="sources-title">Web sources</div>
            <ul className="sources-list">
              {/* {web.map((r, idx) => {
                // r may be {title, url} or just url string; guard accordingly
                const url = (r && (r.url || r)) || "";
                const title = (r && (r.title || null));
                let label;
                try {
                  if (title) label = title.replace(/ - .*$/, "");
                  else label = new URL(url).hostname;
                } catch {
                  label = url;
                }
                return (
                  <li key={idx} className="source-item">
                    <a href={url} target="_blank" rel="noopener noreferrer" className="source-link">
                      🔗 {label}
                    </a>
                  </li>
                );
              })} */}
              {web.map((r, idx) => {
                // r is expected to be {title, link, snippet}
                const url = r?.link || "";           // use 'link' from your Python function
                const title = r?.title || null;      // title from search results
                let label;

                try {
                  if (title) label = title.replace(/ - .*$/, ""); // clean up titles if needed
                  else label = new URL(url).hostname;             // fallback to domain
                } catch {
                  label = url;                                    // fallback if URL is invalid
                }

                return (
                  <li key={idx} className="source-item">
                    <a href={url} target="_blank" rel="noopener noreferrer" className="source-link">
                      🔗 {label}
                    </a>
                  </li>
                );
              })}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}
