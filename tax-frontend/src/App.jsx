import React, { useState, useEffect, useRef } from 'react';
import { chat, getHistory, taxCalc, checkHealth, explainTax, submitDispute } from './api';
import './App.css';

// Icons (using emojis for simplicity if icons package fails, but using text is safer)
// We defined react-icons in package.json but sometimes install fails. We'll use emojis/text.

function App() {
    // --- State ---
    const [activeTab, setActiveTab] = useState("chat"); // chat, dispute
    const [history, setHistory] = useState([]);
    const [messages, setMessages] = useState([]); // Current chat session
    const [input, setInput] = useState("");
    const [loading, setLoading] = useState(false);
    const [health, setHealth] = useState("checking"); // checking, ok, error

    // Tax State
    const [taxInput, setTaxInput] = useState({
        monthly_income: 100000,
        is_freelancer: true,
        foreign_income: true,
        filer: true
    });
    const [reasoningMode, setReasoningMode] = useState(false);
    const [taxResult, setTaxResult] = useState(null);
    const [explanation, setExplanation] = useState(null);
    const [taxLoading, setTaxLoading] = useState(false);

    // Dispute State
    const [disputeText, setDisputeText] = useState("");
    const [disputeResult, setDisputeResult] = useState(null);
    const [disputeLoading, setDisputeLoading] = useState(false);

    const messagesEndRef = useRef(null);

    // --- Effects ---
    useEffect(() => {
        // Initial Load
        refreshHistory();
        checkBackend();

        // Greeting
        setMessages([{
            role: 'ai',
            content: "Hello! I am your Pakistan Tax Assistant. Ask me about tax laws or calculate your taxes.",
            sources: []
        }]);
    }, []);

    useEffect(() => {
        scrollToBottom();
    }, [messages]);

    // --- Actions ---
    const checkBackend = async () => {
        const res = await checkHealth();
        if (res.status === 'ok') setHealth('ok');
        else setHealth('error');
    };

    const refreshHistory = async () => {
        const data = await getHistory();
        if (Array.isArray(data)) setHistory(data);
    };

    const scrollToBottom = () => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    };

    const handleSend = async () => {
        if (!input.trim() || loading) return;

        const userMsg = input;
        setInput("");
        setLoading(true);

        // Add User Message
        const newMessages = [...messages, { role: 'user', content: userMsg }];
        setMessages(newMessages);

        // API Call
        const res = await chat(userMsg);

        // Add AI Response
        setMessages(prev => [...prev, {
            role: 'ai',
            content: res.answer,
            sources: res.sources || []
        }]);

        setLoading(false);
        refreshHistory(); // Update history panel
    };

    const handleKeyDown = (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            handleSend();
        }
    };

    const loadHistoryItem = (item) => {
        // When clicking history, we can either clear chat and show that interaction
        // or append it. Let's clear and show that interaction context + answer.
        setMessages([
            { role: 'user', content: item.question },
            { role: 'ai', content: item.answer, sources: item.sources }
        ]);
        setActiveTab("chat");
    };

    const handleTaxCalc = async () => {
        setTaxLoading(true);
        setTaxResult(null);
        setExplanation(null);

        try {
            if (reasoningMode) {
                // Call metadata + theory endpoint
                const res = await explainTax({
                    income_data: taxInput,
                    user_context: "General Inquiry"
                });

                if (res && res.calculation) {
                    setTaxResult(res.calculation); // standard calc part
                }

                if (res && res.explanation) {
                    setExplanation({
                        data: res.explanation,
                        sources: res.sources || []
                    });
                } else {
                    // Fallback if explanation is missing
                    setExplanation({
                        data: { summary: "AI could not generate an explanation.", error: true },
                        sources: []
                    });
                }

            } else {
                const res = await taxCalc(taxInput);
                setTaxResult(res);
            }
        } catch (error) {
            console.error("Tax Calc Error:", error);
            setTaxResult({
                tax_payable: 0,
                annual_income: 0,
                taxable_income: 0,
                message: "Error calculating tax. Please check backend."
            });
            setExplanation({
                data: { summary: "System Error: Unable to reach AI service.", error: true },
                sources: []
            });
        } finally {
            setTaxLoading(false);
        }
    };

    const handleDisputeSubmit = async () => {
        if (!disputeText.trim()) return;
        setDisputeLoading(true);
        setDisputeResult(null);

        const res = await submitDispute({
            dispute_text: disputeText,
            user_profile: { note: "User provided no profile" }
        });

        setDisputeResult(res);
        setDisputeLoading(false);
    };

    return (
        <div className="app-container">

            {/* LEFT: History */}
            <div className="history-panel">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <h3 className="history-title">Recent Chats</h3>
                    <button onClick={refreshHistory} style={{ background: 'none', border: 'none', color: 'var(--primary)', cursor: 'pointer' }}>↻</button>
                </div>

                {history.length === 0 && <div style={{ color: '#64748b', fontSize: '0.8rem' }}>No history yet.</div>}

                {history.map((item) => (
                    <div key={item._id} className="history-item" onClick={() => loadHistoryItem(item)}>
                        <div style={{ fontWeight: '500', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                            {item.question}
                        </div>
                        <span className="history-time">
                            {new Date(item.timestamp).toLocaleDateString()}
                        </span>
                    </div>
                ))}

                <div style={{ marginTop: 'auto', paddingTop: '1rem', borderTop: '1px solid #334155' }}>
                    <button
                        className={`tab-btn ${activeTab === 'chat' ? 'active' : ''}`}
                        onClick={() => setActiveTab('chat')}
                        style={{ width: '100%', marginBottom: '0.5rem' }}
                    >
                        💬 General Chat
                    </button>
                    <button
                        className={`tab-btn ${activeTab === 'dispute' ? 'active' : ''}`}
                        onClick={() => setActiveTab('dispute')}
                        style={{ width: '100%' }}
                    >
                        ⚖️ Dispute Advisor
                    </button>
                </div>
            </div>

            {/* CENTER: Main Content (Chat or Dispute) */}
            <div className="chat-panel">
                <div className="chat-header">
                    <h1>Tax AI Assistant 🇵🇰</h1>
                    <div className={`status-badge ${health === 'error' ? 'error' : ''}`}>
                        Backend: {health.toUpperCase()}
                    </div>
                </div>

                {activeTab === 'chat' ? (
                    <>
                        <div className="messages-area">
                            {messages.map((msg, idx) => (
                                <div key={idx} className={msg.role === 'user' ? 'message-user' : 'message-ai'}>
                                    <div className={msg.role === 'user' ? 'bubble-user' : 'bubble-ai'}>
                                        <div style={{ whiteSpace: 'pre-wrap' }}>{msg.content}</div>

                                        {/* Sources (only for AI) */}
                                        {msg.sources && msg.sources.length > 0 && (
                                            <div className="sources-container">
                                                <div style={{ fontSize: '0.8rem', color: '#94a3b8', marginTop: '0.5rem', fontWeight: 'bold' }}>SOURCES:</div>
                                                <div className="source-cards">
                                                    {msg.sources.map((src, i) => (
                                                        <div key={i} className="source-card">
                                                            <span className="source-meta">📄 {src.source_file} (Page {src.page})</span>
                                                            <div>"{src.snippet}..."</div>
                                                        </div>
                                                    ))}
                                                </div>
                                            </div>
                                        )}
                                    </div>
                                </div>
                            ))}
                            {loading && (
                                <div className="message-ai">
                                    <div className="bubble-ai" style={{ color: '#94a3b8' }}>
                                        Thinking...
                                    </div>
                                </div>
                            )}
                            <div ref={messagesEndRef} />
                        </div>

                        <div className="input-area">
                            <div className="chat-input-wrapper">
                                <textarea
                                    className="chat-input"
                                    placeholder="Ask about freelance taxes..."
                                    rows="1"
                                    value={input}
                                    onChange={e => setInput(e.target.value)}
                                    onKeyDown={handleKeyDown}
                                    disabled={loading}
                                />
                                <button className="send-btn" onClick={handleSend} disabled={loading || !input.trim()}>
                                    ➤
                                </button>
                            </div>
                        </div>
                    </>
                ) : (
                    <div className="dispute-container" style={{ padding: '1rem', overflowY: 'auto', height: '100%' }}>
                        <h2>⚖️ AI Tax Dispute Advisor</h2>
                        <p style={{ color: '#94a3b8', marginBottom: '1rem' }}>
                            Describe your issue (e.g., "Bank deducted 15% instead of 1% on my export income").
                            The AI will analyze the law, suggest steps, and draft a formal letter.
                        </p>

                        <textarea
                            className="chat-input"
                            style={{ width: '100%', minHeight: '100px', borderRadius: '0.5rem', padding: '1rem', marginBottom: '1rem' }}
                            placeholder="Describe your tax dispute here..."
                            value={disputeText}
                            onChange={e => setDisputeText(e.target.value)}
                        />

                        <button className="calc-btn" onClick={handleDisputeSubmit} disabled={disputeLoading}>
                            {disputeLoading ? "Analyzing Case..." : "Analyze Dispute & Draft Letter"}
                        </button>

                        {disputeResult && disputeResult.result && !disputeResult.result.error && (
                            <div className="dispute-result" style={{ marginTop: '2rem' }}>
                                <div className="result-card" style={{ borderColor: '#f59e0b', background: 'rgba(245, 158, 11, 0.1)' }}>
                                    <h3>🔍 Analysis</h3>
                                    <p><strong>UseType:</strong> {(disputeResult.result?.classification?.dispute_type || "Unknown").replace(/_/g, ' ').toUpperCase()}</p>
                                    <p><strong>Confidence:</strong> {Math.round((disputeResult.result?.classification?.confidence || 0) * 100)}%</p>

                                    <h4>Action Plan</h4>
                                    <ul>
                                        {disputeResult.result.guidance?.steps?.map((step, i) => <li key={i}>{step}</li>)}
                                    </ul>
                                </div>

                                {disputeResult.result.draft_letter && (
                                    <div className="result-card" style={{ marginTop: '1rem', whiteSpace: 'pre-wrap', fontFamily: 'monospace' }}>
                                        <h3>📝 Draft Letter</h3>
                                        <hr style={{ borderColor: '#334155', margin: '0.5rem 0' }} />
                                        <strong>Subject: {disputeResult.result.draft_letter.subject}</strong>
                                        <br /><br />
                                        {disputeResult.result.draft_letter.body}
                                    </div>
                                )}
                            </div>
                        )}
                        {disputeResult?.result?.error && (
                            <div className="message-ai" style={{ marginTop: '1rem', color: 'red' }}>
                                Error: {disputeResult.result.error}
                            </div>
                        )}
                    </div>
                )}
            </div>

            {/* RIGHT: Tax Calculator */}
            <div className="tax-panel">
                <div className="tax-header">Calculators</div>

                <div className="form-group">
                    <label className="form-label">Monthly Income (PKR)</label>
                    <input
                        type="number"
                        className="form-input"
                        placeholder="e.g. 500000"
                        value={taxInput.monthly_income}
                        onChange={e => setTaxInput({ ...taxInput, monthly_income: Number(e.target.value) })}
                    />
                </div>

                <div className="form-group">
                    <label className="form-label">Income Source</label>
                    <select
                        className="form-input"
                        value={taxInput.is_freelancer ? (taxInput.foreign_income ? "freelancer_foreign" : "freelancer_local") : "business"}
                        onChange={(e) => {
                            const val = e.target.value;
                            if (val === "business") setTaxInput({ ...taxInput, is_freelancer: false, foreign_income: false });
                            if (val === "freelancer_local") setTaxInput({ ...taxInput, is_freelancer: true, foreign_income: false });
                            if (val === "freelancer_foreign") setTaxInput({ ...taxInput, is_freelancer: true, foreign_income: true });
                        }}
                    >
                        <option value="business">Local Business / Salary</option>
                        <option value="freelancer_local">Freelancer (Local Clients)</option>
                        <option value="freelancer_foreign">Freelancer (Export/PSEB)</option>
                    </select>
                </div>

                <div className="form-group" style={{ background: 'rgba(255,255,255,0.05)', padding: '0.8rem', borderRadius: '0.5rem' }}>
                    <label className="form-label" style={{ marginBottom: '0.5rem', display: 'block' }}>Tax Filer Status</label>
                    <div style={{ display: 'flex', gap: '1rem' }}>
                        <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer' }}>
                            <input
                                type="radio"
                                name="filerStatus"
                                checked={taxInput.filer}
                                onChange={() => setTaxInput({ ...taxInput, filer: true })}
                            />
                            Active Filer
                        </label>
                        <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer', color: '#fb7185' }}>
                            <input
                                type="radio"
                                name="filerStatus"
                                checked={!taxInput.filer}
                                onChange={() => setTaxInput({ ...taxInput, filer: false })}
                            />
                            Non-Filer
                        </label>
                    </div>
                </div>

                <div className="form-group" style={{ marginTop: '0.5rem' }}>
                    <div className="toggle-container" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer' }} onClick={() => setReasoningMode(!reasoningMode)}>
                        <div className={`toggle-switch ${reasoningMode ? 'on' : 'off'}`}
                            style={{ width: '40px', height: '20px', background: reasoningMode ? '#10b981' : '#334155', borderRadius: '20px', position: 'relative', transition: '0.3s' }}>
                            <div style={{ width: '16px', height: '16px', background: 'white', borderRadius: '50%', position: 'absolute', top: '2px', left: reasoningMode ? '22px' : '2px', transition: '0.3s' }} />
                        </div>
                        <span style={{ fontSize: '0.9rem', color: reasoningMode ? '#10b981' : '#94a3b8' }}>
                            🤖 Explain My Tax (AI)
                        </span>
                    </div>
                </div>

                <button className="calc-btn" onClick={handleTaxCalc} disabled={taxLoading}>
                    {taxLoading ? (reasoningMode ? "AI Thinking..." : "Calculating...") : "Calculate Tax"}
                </button>

                {taxResult && (
                    <div className="result-card">
                        <div className="result-row">
                            <span>Annual Income:</span>
                            <span>{taxResult.annual_income.toLocaleString()}</span>
                        </div>
                        <div className="result-row">
                            <span>Taxable:</span>
                            <span>{taxResult.taxable_income.toLocaleString()}</span>
                        </div>
                        <div className="result-row result-total">
                            <span>Tax Payable:</span>
                            <span>PKR {taxResult.tax_payable.toLocaleString()}</span>
                        </div>
                        <div style={{ fontSize: '0.8rem', marginTop: '0.5rem', color: '#d1fae5' }}>
                            {taxResult.message}
                        </div>
                    </div>
                )}

                {/* AI Explanation Rendering */}
                {explanation && explanation.data && !explanation.data.error && (
                    <div className="explanation-card" style={{ marginTop: '1rem', background: '#0f172a', padding: '0.8rem', borderRadius: '0.5rem', border: '1px solid #334155' }}>
                        <h4 style={{ margin: '0 0 0.5rem 0', color: '#38bdf8' }}>🧠 AI Reasoning</h4>

                        <div style={{ fontSize: '0.85rem', marginBottom: '0.5rem' }}>{explanation.data.summary}</div>

                        <details style={{ marginBottom: '0.5rem' }}>
                            <summary style={{ cursor: 'pointer', color: '#94a3b8', fontSize: '0.8rem' }}>Step-by-Step Logic</summary>
                            <ul style={{ paddingLeft: '1rem', fontSize: '0.8rem', color: '#cbd5e1' }}>
                                {Array.isArray(explanation.data.step_by_step) ? (
                                    explanation.data.step_by_step.map((s, i) => <li key={i}>{s}</li>)
                                ) : (
                                    <li>No detailed steps provided.</li>
                                )}
                            </ul>
                        </details>

                        <details open>
                            <summary style={{ cursor: 'pointer', color: '#94a3b8', fontSize: '0.8rem' }}>Legal Citations</summary>
                            {Array.isArray(explanation.data.legal_basis) ? (
                                explanation.data.legal_basis.map((leg, i) => (
                                    <div key={i} style={{ marginTop: '0.3rem', paddingLeft: '0.5rem', borderLeft: '2px solid #38bdf8' }}>
                                        <div style={{ fontWeight: 'bold', fontSize: '0.8rem' }}>{leg.section || "Section N/A"}</div>
                                        <div style={{ fontSize: '0.75rem', fontStyle: 'italic' }}>"{leg.quote_snippet || "..."}"</div>
                                        <div style={{ fontSize: '0.7rem', color: '#64748b' }}>Source: {leg.source_pdf || "Unknown"} (Page {leg.page || "?"})</div>
                                    </div>
                                ))
                            ) : (
                                <div style={{ fontSize: '0.8rem', color: '#94a3b8', fontStyle: 'italic', marginTop: '0.5rem' }}>
                                    No specific legal citations found.
                                </div>
                            )}
                        </details>
                    </div>
                )}
            </div>

        </div>
    );
}

export default App;
