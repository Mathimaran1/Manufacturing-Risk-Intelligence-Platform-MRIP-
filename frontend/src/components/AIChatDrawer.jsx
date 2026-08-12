import React, { useState } from 'react';
import { askAIChatbot } from '../services/mripService';

const AIChatDrawer = ({ activeSOId = 'SO0202' }) => {
  const [messages, setMessages] = useState([
    {
      sender: 'ai',
      text: `Hi! I am your AI Supply Chain Advisor. I am here to assist you with order risk explanations, supplier delay bottlenecks, and financial analysis for Sales Order ${activeSOId}. How can I help you today?`
    }
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSend = async (e) => {
    e.preventDefault();
    if (!input.trim() || loading) return;

    const userText = input.trim();
    setInput('');
    setMessages((prev) => [...prev, { sender: 'user', text: userText }]);
    setLoading(true);

    try {
      const res = await askAIChatbot(userText, activeSOId);
      setMessages((prev) => [
        ...prev,
        { sender: 'ai', text: res.answer || res.response || "No response received from AI Advisor." }
      ]);
    } catch (err) {
      console.error('AI chat error:', err);
      setMessages((prev) => [
        ...prev,
        { sender: 'ai', text: 'AI Advisor is currently unavailable. Please check the backend connection and try again.' }
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="rent-card" style={{ maxWidth: '900px' }}>
      <div style={{ paddingBottom: '1rem', borderBottom: '1px solid var(--border-light)', marginBottom: '1rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div>
          <h3 style={{ fontSize: '1.2rem', fontWeight: 900, color: 'var(--black-primary)' }}>
            Conversational Supply Intelligence
          </h3>
          <span style={{ fontSize: '0.82rem', color: 'var(--text-muted)' }}>
            Real-Time Graph & ML Risk Context Active for Sales Order: <strong>{activeSOId}</strong>
          </span>
        </div>
        <span className="tag-badge tag-sky" style={{ fontWeight: 800 }}>
          Live LLM Connected
        </span>
      </div>

      <div style={{ minHeight: '320px', maxHeight: '460px', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '0.85rem', paddingRight: '0.5rem', marginBottom: '1.25rem' }}>
        {messages.map((m, idx) => (
          <div
            key={idx}
            style={{
              alignSelf: m.sender === 'user' ? 'flex-end' : 'flex-start',
              maxWidth: '80%',
              padding: '0.85rem 1.1rem',
              borderRadius: '12px',
              fontSize: '0.92rem',
              lineHeight: '1.5',
              background: m.sender === 'user' ? 'var(--sky-blue)' : 'var(--bg-card-muted)',
              color: 'var(--black-primary)',
              fontWeight: m.sender === 'user' ? 700 : 500,
              border: `1px solid ${m.sender === 'user' ? 'var(--sky-blue-border)' : 'var(--border-light)'}`
            }}
          >
            {m.text}
          </div>
        ))}
        {loading && (
          <div
            style={{
              alignSelf: 'flex-start',
              maxWidth: '80%',
              padding: '0.85rem 1.1rem',
              borderRadius: '12px',
              fontSize: '0.88rem',
              background: 'var(--bg-card-muted)',
              color: 'var(--text-muted)',
              fontStyle: 'italic',
              border: '1px solid var(--border-light)'
            }}
          >
            AI Advisor is analyzing order dependencies & supply risk...
          </div>
        )}
      </div>

      <form onSubmit={handleSend} style={{ display: 'flex', gap: '0.75rem' }}>
        <input
          type="text"
          className="form-input"
          placeholder={`Ask AI about order ${activeSOId} (e.g. why is order delayed?)...`}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          style={{ flex: 1 }}
        />
        <button type="submit" className="btn-sky" style={{ padding: '0.75rem 1.5rem' }} disabled={loading}>
          Send
        </button>
      </form>
    </div>
  );
};

export default AIChatDrawer;
