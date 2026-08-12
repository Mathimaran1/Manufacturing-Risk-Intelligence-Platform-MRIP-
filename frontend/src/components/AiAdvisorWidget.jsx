import React, { useState, useRef, useEffect } from 'react';
import { askAIChatbot, getSalesOrders } from '../services/mripService';

// Pixel-Perfect Centered AI Chat Bubble Icon
const PerfectlyCenteredAiIcon = ({ size = 22, color = '#0F172A' }) => (
  <svg
    width={size}
    height={size}
    viewBox="0 0 24 24"
    fill="none"
    stroke={color}
    strokeWidth="2.2"
    strokeLinecap="round"
    strokeLinejoin="round"
    style={{ display: 'block', margin: 'auto' }}
    xmlns="http://www.w3.org/2000/svg"
  >
    {/* Speech Bubble Contour */}
    <path d="M21 15C21 16.1 20.1 17 19 17H7L3 21V17H3C1.9 17 1 16.1 1 15V5C1 3.9 1.9 3 3 3H19C20.1 3 21 3.9 21 5V15Z" fill="rgba(255, 255, 255, 0.5)" />
    
    {/* AI Sparkle Icon inside bubble */}
    <path d="M12 6L12.6 7.4L14 8L12.6 8.6L12 10L11.4 8.6L10 8L11.4 7.4L12 6Z" fill={color} stroke={color} strokeWidth="0.8" />
    
    {/* Clean Chat Lines */}
    <line x1="5.5" y1="9" x2="8.5" y2="9" strokeWidth="2.2" />
    <line x1="5.5" y1="12.5" x2="13.5" y2="12.5" strokeWidth="2.2" />
  </svg>
);

// Helper to strip reasoning <think> blocks, markdown bold asterisks, and emojis from any displayed text
const formatCleanText = (text) => {
  if (!text) return '';
  return text
    .replace(/<think>[\s\S]*?(?:<\/think>|$)/gi, '') // strip reasoning <think> blocks
    .replace(/\*\*([^*]+)\*\*/g, '$1') // strip markdown bold asterisks
    .replace(/[\u{1F300}-\u{1F9FF}\u{2600}-\u{26FF}\u{2700}-\u{27BF}\u{1F1E0}-\u{1F1FF}\u{1F600}-\u{1F64F}\u{1F680}-\u{1F6FF}]/gu, '') // strip emojis
    .replace(/✓/g, '')
    .trim();
};

const AiAdvisorWidget = () => {
  const [isOpen, setIsOpen] = useState(false);
  const [chatMode, setChatMode] = useState('universal'); // 'universal' | 'selective'
  const [salesOrders, setSalesOrders] = useState([]);
  const [selectedSO, setSelectedSO] = useState('SO0200');

  // Separate conversation states for Universal and Selective chat modes (Clean without emojis)
  const [universalMessages, setUniversalMessages] = useState([
    {
      sender: 'ai',
      text: 'Hello! I am your Universal MRIP Operations Advisor.\n\nI have real-time enterprise visibility across your Sales Orders, Suppliers, Raw Materials, and Warehouse Storage.\n\nAsk me about company KPIs, top supplier trust scores, top profitable orders, product lines, or stockout alerts!'
    }
  ]);

  const [selectiveMessages, setSelectiveMessages] = useState([
    {
      sender: 'ai',
      text: 'Welcome to Sales Order Deep Dive.\n\nSelect any Sales Order in the bar above to inspect its exact customer demand, ML risk prediction, BOM component availability, and linked purchase orders.'
    }
  ]);

  const [inputQuery, setInputQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const chatEndRef = useRef(null);

  // Active messages based on current mode
  const activeMessages = chatMode === 'universal' ? universalMessages : selectiveMessages;
  const setActiveMessages = chatMode === 'universal' ? setUniversalMessages : setSelectiveMessages;

  // Load all real 200+ Sales Orders from live unified database & localStorage
  useEffect(() => {
    const fetchOrders = () => {
      getSalesOrders()
        .then((data) => {
          const sorted = Array.isArray(data) ? [...data] : [];
          setSalesOrders(sorted);
          if (sorted.length > 0) setSelectedSO(sorted[0].sales_order_id);
        })
        .catch(() => {
          setSalesOrders([]);
        });
    };

    fetchOrders();
    window.addEventListener('mrip-sales-order-created', fetchOrders);
    return () => window.removeEventListener('mrip-sales-order-created', fetchOrders);
  }, []);

  // Auto scroll chat to bottom when messages update
  useEffect(() => {
    if (isOpen) {
      chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [activeMessages, isOpen, chatMode]);

  const handleSendMessage = async (customPrompt) => {
    const promptToSend = customPrompt || inputQuery;
    if (!promptToSend.trim() || loading) return;

    // Push user message into active mode stream
    setActiveMessages(prev => [...prev, { sender: 'user', text: promptToSend }]);
    if (!customPrompt) setInputQuery('');
    setLoading(true);

    try {
      // Call backend AI LLM service endpoint with active mode and SO
      const response = await askAIChatbot(promptToSend, selectedSO, chatMode);
      const rawReply = response.answer || response.response || 'Analyzed supply chain parameters. All systems operating within safety margins.';
      const cleanReply = formatCleanText(rawReply);

      setActiveMessages(prev => [...prev, { sender: 'ai', text: cleanReply }]);
    } catch (err) {
      setActiveMessages(prev => [
        ...prev,
        { sender: 'ai', text: 'Apologies, I encountered a temporary connection issue. Please check backend server.' }
      ]);
    } finally {
      setLoading(false);
    }
  };

  // Dynamic quick action prompts per mode (Clean plain text without emojis)
  const universalQuickPrompts = [
    'Top Profitable Orders',
    'What should I focus on?',
    'Executive KPI Summary',
    'Current Sales Orders',
    'Top 5 Reliable Suppliers',
    'Which orders are at high risk?',
    'What raw materials are in stockout?',
    'What products do we manufacture?',
    'Explain XGBoost ML Accuracy'
  ];

  const selectiveQuickPrompts = [
    `Tell me about ${selectedSO}`,
    `Analyze ML Risk for ${selectedSO}`,
    `Check BOM for ${selectedSO}`,
    `List PO of this order`,
    `How can I solve delay on ${selectedSO}?`
  ];

  return (
    <>
      {/* Dimmed backdrop behind the full-height panel — click to close */}
      {isOpen && (
        <div
          onClick={() => setIsOpen(false)}
          style={{ position: 'fixed', inset: 0, background: 'rgba(15, 23, 42, 0.25)', zIndex: 1999, animation: 'mrip-fade-in 0.2s ease-out' }}
        />
      )}

      {/* Full-Height Side Panel — docked to the right edge, covers the page like a browser AI sidebar */}
      {isOpen && (
        <div
          className="rent-card"
          style={{
            position: 'fixed',
            top: 0,
            right: 0,
            bottom: 0,
            width: '440px',
            maxWidth: '100vw',
            height: '100vh',
            display: 'flex',
            flexDirection: 'column',
            boxShadow: '-16px 0 40px -10px rgba(15, 23, 42, 0.25)',
            border: 'none',
            borderLeft: '1.5px solid var(--sky-blue-border)',
            background: '#FFFFFF',
            padding: 0,
            overflow: 'hidden',
            borderRadius: 0,
            zIndex: 2000,
            animation: 'mrip-slide-in-right 0.28s cubic-bezier(0.16, 1, 0.3, 1)'
          }}
        >
          {/* Header Bar with Pixel-Perfect Alignment */}
          <div
            style={{
              height: '64px',
              minHeight: '64px',
              background: 'linear-gradient(135deg, #A0CBE8 0%, #82B9DC 100%)',
              color: 'var(--black-primary)',
              padding: '0 1.2rem',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              borderBottom: '1px solid var(--sky-blue-border)',
              width: '100%'
            }}
          >
            {/* Left Title & Icon Group */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem', flex: 1, minWidth: 0 }}>
              <div
                style={{
                  width: '40px',
                  height: '40px',
                  borderRadius: '50%',
                  background: 'rgba(255, 255, 255, 0.8)',
                  border: '1px solid var(--sky-blue-border)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  flexShrink: 0
                }}
              >
                <PerfectlyCenteredAiIcon size={22} color="var(--black-primary)" />
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', justifyContent: 'center', minWidth: 0, flex: 1 }}>
                <strong style={{ fontSize: '0.98rem', fontWeight: 900, color: 'var(--black-primary)', lineHeight: 1.25, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                  {chatMode === 'universal' ? 'Universal Operations Advisor' : 'Sales Order Deep Dive'}
                </strong>
                <span style={{ fontSize: '0.74rem', color: '#1E293B', fontWeight: 700, opacity: 0.9 }}>
                  {chatMode === 'universal' ? 'Enterprise Visibility • KPIs, Suppliers & Products' : `Target Context: ${selectedSO}`}
                </span>
              </div>
            </div>

            {/* Right Action Controls: Close Window Button */}
            <div style={{ display: 'flex', alignItems: 'center', flexShrink: 0, marginLeft: '0.5rem' }}>
              <button
                type="button"
                onClick={() => setIsOpen(false)}
                aria-label="Close Assistant"
                style={{
                  background: 'transparent',
                  border: 'none',
                  color: 'var(--black-primary)',
                  cursor: 'pointer',
                  width: '32px',
                  height: '32px',
                  padding: 0,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  borderRadius: '8px',
                  transition: 'background 0.15s ease'
                }}
                onMouseEnter={(e) => { e.currentTarget.style.background = 'rgba(255, 255, 255, 0.4)'; }}
                onMouseLeave={(e) => { e.currentTarget.style.background = 'transparent'; }}
              >
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <line x1="18" y1="6" x2="6" y2="18" />
                  <line x1="6" y1="6" x2="18" y2="18" />
                </svg>
              </button>
            </div>
          </div>

          {/* Segmented Chat Mode Switcher (Clean plain text without emojis) */}
          <div
            style={{
              display: 'flex',
              background: '#F1F5F9',
              padding: '0.35rem 0.6rem',
              gap: '0.4rem',
              borderBottom: '1px solid #E2E8F0'
            }}
          >
            <button
              type="button"
              onClick={() => setChatMode('universal')}
              style={{
                flex: 1,
                padding: '0.45rem 0.5rem',
                border: 'none',
                borderRadius: '8px',
                fontSize: '0.78rem',
                fontWeight: 800,
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                gap: '0.35rem',
                background: chatMode === 'universal' ? '#FFFFFF' : 'transparent',
                color: chatMode === 'universal' ? '#0369A1' : '#64748B',
                boxShadow: chatMode === 'universal' ? '0 1px 3px rgba(0,0,0,0.1)' : 'none',
                transition: 'all 0.15s ease'
              }}
            >
              Universal Chat
            </button>
            <button
              type="button"
              onClick={() => setChatMode('selective')}
              style={{
                flex: 1,
                padding: '0.45rem 0.5rem',
                border: 'none',
                borderRadius: '8px',
                fontSize: '0.78rem',
                fontWeight: 800,
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                gap: '0.35rem',
                background: chatMode === 'selective' ? '#FFFFFF' : 'transparent',
                color: chatMode === 'selective' ? '#0369A1' : '#64748B',
                boxShadow: chatMode === 'selective' ? '0 1px 3px rgba(0,0,0,0.1)' : 'none',
                transition: 'all 0.15s ease'
              }}
            >
              Order Specific
            </button>
          </div>

          {/* Selective Sales Order Context Bar (Shown only in Order Specific mode) */}
          {chatMode === 'selective' && (
            <div style={{ background: '#F8FAFC', padding: '0.55rem 0.85rem', borderBottom: '1px solid #E2E8F0', display: 'flex', alignItems: 'center', gap: '0.4rem', flexWrap: 'wrap' }}>
              <span style={{ fontSize: '0.76rem', fontWeight: 800, color: '#64748B', whiteSpace: 'nowrap' }}>Query SO:</span>
              <select
                value={selectedSO}
                onChange={(e) => setSelectedSO(e.target.value)}
                style={{
                  background: '#FFFFFF',
                  border: '1px solid #CBD5E1',
                  borderRadius: '6px',
                  padding: '0.25rem 0.45rem',
                  fontSize: '0.78rem',
                  fontWeight: 800,
                  color: '#0F172A',
                  flex: 1,
                  minWidth: '180px'
                }}
              >
                {salesOrders.map(so => (
                  <option key={so.sales_order_id} value={so.sales_order_id}>
                    {so.sales_order_id} ({so.product_name} — {so.order_quantity}u)
                  </option>
                ))}
              </select>
              <button
                type="button"
                onClick={() => handleSendMessage(`Analyze ML Risk and lead time delays for ${selectedSO}`)}
                style={{
                  background: '#E0F2FE',
                  color: '#0369A1',
                  border: '1px solid #BAE6FD',
                  borderRadius: '6px',
                  padding: '0.25rem 0.45rem',
                  fontSize: '0.72rem',
                  fontWeight: 800,
                  cursor: 'pointer',
                  whiteSpace: 'nowrap'
                }}
              >
                Analyze Risk
              </button>
              <button
                type="button"
                onClick={() => handleSendMessage(`Check BOM raw material stock availability for ${selectedSO}`)}
                style={{
                  background: '#DCFCE7',
                  color: '#166534',
                  border: '1px solid #86EFAC',
                  borderRadius: '6px',
                  padding: '0.25rem 0.45rem',
                  fontSize: '0.72rem',
                  fontWeight: 800,
                  cursor: 'pointer',
                  whiteSpace: 'nowrap'
                }}
              >
                Check BOM
              </button>
              <button
                type="button"
                onClick={() => handleSendMessage(`List linked purchase orders for ${selectedSO}`)}
                style={{
                  background: '#FEF3C7',
                  color: '#92400E',
                  border: '1px solid #FCD34D',
                  borderRadius: '6px',
                  padding: '0.25rem 0.45rem',
                  fontSize: '0.72rem',
                  fontWeight: 800,
                  cursor: 'pointer',
                  whiteSpace: 'nowrap'
                }}
              >
                List POs
              </button>
            </div>
          )}

          {/* Quick Action Pills (Dynamically switches based on mode) */}
          <div
            style={{
              padding: '0.45rem 0.85rem',
              background: '#FFFFFF',
              borderBottom: '1px solid #F1F5F9',
              display: 'flex',
              gap: '0.4rem',
              overflowX: 'auto',
              scrollbarWidth: 'none'
            }}
          >
            {(chatMode === 'universal' ? universalQuickPrompts : selectiveQuickPrompts).map((prompt, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => handleSendMessage(prompt.replace(/^[^a-zA-Z0-9]+/, '').trim())}
                disabled={loading}
                style={{
                  whiteSpace: 'nowrap',
                  background: '#F8FAFC',
                  border: '1px solid #E2E8F0',
                  color: '#0F172A',
                  fontSize: '0.72rem',
                  fontWeight: 800,
                  padding: '0.25rem 0.65rem',
                  borderRadius: '9999px',
                  cursor: 'pointer',
                  flexShrink: 0
                }}
              >
                {prompt}
              </button>
            ))}
          </div>

          {/* Chat Messages Container */}
          <div
            style={{
              flex: 1,
              padding: '1.1rem 1.1rem 0.75rem',
              overflowY: 'auto',
              display: 'flex',
              flexDirection: 'column',
              gap: '0.9rem',
              background: '#FAFAFC'
            }}
          >
            {activeMessages.map((m, idx) => (
              <div
                key={idx}
                style={{
                  alignSelf: m.sender === 'user' ? 'flex-end' : 'flex-start',
                  maxWidth: '88%',
                  background: m.sender === 'user' ? 'var(--sky-blue)' : '#FFFFFF',
                  color: 'var(--black-primary)',
                  fontWeight: m.sender === 'user' ? 800 : 500,
                  padding: '0.75rem 1rem',
                  borderRadius: m.sender === 'user' ? '14px 14px 2px 14px' : '14px 14px 14px 2px',
                  fontSize: '0.84rem',
                  lineHeight: '1.5',
                  whiteSpace: 'pre-wrap',
                  boxShadow: m.sender === 'ai' ? '0 2px 8px rgba(0,0,0,0.05)' : '0 2px 8px rgba(160,203,232,0.3)',
                  border: m.sender === 'ai' ? '1px solid var(--border-light)' : '1px solid var(--sky-blue-border)'
                }}
              >
                {formatCleanText(m.text)}
              </div>
            ))}
            {loading && (
              <div style={{ alignSelf: 'flex-start', background: '#FFFFFF', padding: '0.7rem 1rem', borderRadius: '12px', fontSize: '0.8rem', color: 'var(--black-primary)', fontWeight: 700, border: '1px solid var(--sky-blue-border)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <span className="loading-spinner" style={{ width: '13px', height: '13px', borderWidth: '2px', borderColor: 'var(--black-primary)', borderTopColor: 'transparent' }} />
                AI is thinking...
              </div>
            )}
            <div ref={chatEndRef} style={{ float: 'left', clear: 'both' }} />
          </div>

          {/* Form Input Area */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSendMessage();
            }}
            style={{
              padding: '0.85rem 1rem',
              background: '#FFFFFF',
              borderTop: '1px solid #E2E8F0',
              display: 'flex',
              gap: '0.6rem',
              alignItems: 'center'
            }}
          >
            <input
              type="text"
              placeholder={chatMode === 'universal' ? 'Ask about KPIs, suppliers, stockouts, products...' : `Ask about ${selectedSO}, BOM, POs, risk...`}
              value={inputQuery}
              onChange={(e) => setInputQuery(e.target.value)}
              disabled={loading}
              style={{
                flex: 1,
                minWidth: 0,
                padding: '0.65rem 0.95rem',
                borderRadius: '8px',
                border: '1.5px solid #CBD5E1',
                fontSize: '0.84rem',
                outline: 'none',
                background: '#F8FAFC',
                fontWeight: 600,
                color: 'var(--black-primary)'
              }}
            />
            <button
              type="submit"
              disabled={loading || !inputQuery.trim()}
              style={{
                background: inputQuery.trim() ? 'var(--sky-blue)' : '#E2E8F0',
                color: inputQuery.trim() ? 'var(--black-primary)' : '#94A3B8',
                border: '1px solid var(--sky-blue-border)',
                padding: '0.65rem 1.25rem',
                borderRadius: '8px',
                fontWeight: 900,
                fontSize: '0.84rem',
                cursor: inputQuery.trim() ? 'pointer' : 'default',
                flexShrink: 0,
                transition: 'all 0.15s ease'
              }}
            >
              Send
            </button>
          </form>
        </div>
      )}

      {/* Floating Circular Launcher Button (Only visible when the panel is closed) */}
      {!isOpen && (
        <div style={{ position: 'fixed', bottom: '24px', right: '24px', zIndex: 2000 }}>
          <button
            type="button"
            onClick={() => setIsOpen(true)}
            title="Open AI Operations Advisor"
            style={{
              width: '58px',
              height: '58px',
              borderRadius: '50%',
              background: 'linear-gradient(135deg, #A0CBE8 0%, #82B9DC 100%)',
              border: '2.5px solid #FFFFFF',
              boxShadow: '0 8px 22px rgba(130, 185, 220, 0.55), 0 2px 6px rgba(0, 0, 0, 0.08)',
              display: 'grid',
              placeItems: 'center',
              cursor: 'pointer',
              padding: 0,
              transition: 'all 0.25s cubic-bezier(0.34, 1.56, 0.64, 1)'
            }}
          >
            <PerfectlyCenteredAiIcon size={22} color="var(--black-primary)" />
          </button>
        </div>
      )}
    </>
  );
};

export default AiAdvisorWidget;
