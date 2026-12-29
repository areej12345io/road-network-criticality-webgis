import React, { useEffect, useRef, useState } from "react";
import "./Chatbot.css";

const API_URL = "http://127.0.0.1:8000/api/chat";

const SUGGESTED_QUESTIONS = [
  "How many nodes and roads are in Bonn?",
  "What is the road criticality distribution?",
  "Which road has the highest vulnerability?",
  "How many minimal cut sets are identified?",
];

export default function Chatbot() {
  const [isOpen, setIsOpen] = useState(false);
  const [message, setMessage] = useState("");
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content:
        "Hello! I am the Bonn Road Resilience Assistant. Ask me about network statistics, road criticality, vulnerability, population impacts or minimal cut sets.",
    },
  ]);

  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({
      behavior: "smooth",
    });
  }, [messages, isLoading]);

  async function sendMessage(text = message) {
    const question = text.trim();

    if (!question || isLoading) return;

    setMessages((previous) => [
      ...previous,
      { role: "user", content: question },
    ]);

    setMessage("");
    setIsLoading(true);

    try {
      const response = await fetch(API_URL, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          message: question,
        }),
      });

      if (!response.ok) {
        throw new Error(`Server returned ${response.status}`);
      }

      const data = await response.json();

      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          content: data.answer || "I couldn't generate a response.",
        },
      ]);
    } catch (error) {
      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          content:
            "I couldn't connect to the RoadResilience AI backend. Please check that the FastAPI server is running.",
        },
      ]);

      console.error("Chatbot request failed:", error);
    } finally {
      setIsLoading(false);
    }
  }

  function handleSubmit(event) {
    event.preventDefault();
    sendMessage();
  }

  return (
    <div className="chatbot">
      {isOpen && (
        <section className="chat-window">
          <header className="chat-header">
            <div className="chat-header-info">
              <div className="chat-avatar">AI</div>

              <div>
                <strong>RoadResilience Assistant</strong>
                <span>
                  <i /> Bonn Road Network Analysis
                </span>
              </div>
            </div>

            <button
              className="chat-close"
              onClick={() => setIsOpen(false)}
              aria-label="Close chatbot"
            >
              ×
            </button>
          </header>

          <div className="chat-messages">
            {messages.map((item, index) => (
              <div
                key={index}
                className={`chat-message ${item.role}`}
              >
                <div className="chat-bubble">
                  {item.content}
                </div>
              </div>
            ))}

            {messages.length === 1 && (
              <div className="chat-suggestions">
                <span>Suggested questions</span>

                {SUGGESTED_QUESTIONS.map((question) => (
                  <button
                    key={question}
                    onClick={() => sendMessage(question)}
                    disabled={isLoading}
                  >
                    {question}
                  </button>
                ))}
              </div>
            )}

            {isLoading && (
              <div className="chat-message assistant">
                <div className="chat-bubble chat-typing">
                  <span />
                  <span />
                  <span />
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          <form
            className="chat-input-area"
            onSubmit={handleSubmit}
          >
            <input
              type="text"
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              placeholder="Ask about Bonn's road network..."
              maxLength={1000}
              disabled={isLoading}
            />

            <button
              type="submit"
              disabled={!message.trim() || isLoading}
            >
              Send
            </button>
          </form>
        </section>
      )}

      <button
        className="chat-launcher"
        onClick={() => setIsOpen((previous) => !previous)}
        aria-label={isOpen ? "Close assistant" : "Open assistant"}
      >
        {isOpen ? "×" : "✦"}
      </button>
    </div>
  );
}