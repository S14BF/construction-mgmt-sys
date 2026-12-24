import { useState } from "react";
import api from "../../api";
import "./Chatbot.css";

const Chatbot = () => {
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);

  // Toggle Chat Window
  const toggleChat = () => {
    setIsOpen(!isOpen);
  };

  // Handle user input and send request to Flask
  const sendMessage = async () => {
    const query = input.trim();
    if (!query || sending) return;

    const userMessage = { text: query, sender: "user" };
    setMessages((prev) => [...prev, userMessage]);
    setInput("");
    setSending(true);

    try {
      const response = await api.post("/chat", { query });
      const botMessage = { text: response.data.response, sender: "bot" };
      setMessages((prev) => [...prev, botMessage]);
    } catch (error) {
      console.error("Error fetching response:", error);
      const message = error.response?.data?.error
        || "Could not reach the chatbot. Please try again later.";
      setMessages((prev) => [...prev, { text: message, sender: "bot" }]);
    } finally {
      setSending(false);
    }

  };

  return (
    <div className="chatbot-container">
      {/* Chat Icon */}
      <button
        type="button"
        className="chat-icon"
        title="Open Chatbot"
        aria-label="Open chatbot"
        onClick={toggleChat}
      >
        <img
          src="https://i.ibb.co/fSNP7Rz/icons8-chatgpt-512.png"
          alt="ChatGPT"
          className="chat-icon-img"
        />
      </button>

      {/* Chat Window */}
      {isOpen && (
        <div className="chat-window active">
          <div className="chatbot-header">
            <h3>Construction Chatbot</h3>
            <button type="button" className="close-btn" onClick={toggleChat}>✖</button>
          </div>
          <div className="chatbot-messages" aria-live="polite">
            {messages.map((msg, index) => (
              <div key={index} className={`message ${msg.sender}`}>
                {msg.text}
              </div>
            ))}
            {sending && <div className="message bot" role="status">Thinking...</div>}
          </div>
          <div className="chatbot-input">
            <input
              type="text"
              value={input}
              maxLength={2000}
              disabled={sending}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && sendMessage()}
              placeholder="Ask about construction..."
            />
            <button type="button" onClick={sendMessage} disabled={sending || !input.trim()}>
              {sending ? "Sending..." : "Send"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
};

export default Chatbot;
