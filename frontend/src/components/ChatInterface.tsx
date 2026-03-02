'use client';

import { useState, useRef, useEffect, useCallback } from 'react';
import { Send, Zap, FlaskConical, RotateCcw } from 'lucide-react';
import { streamChat, Namespace } from '@/lib/api';
import MessageBubble, { Message } from './MessageBubble';

interface ChatInterfaceProps {
    namespace: Namespace;
    chunkCount: number;
}

const EXAMPLE_QUERIES = [
    'What is the expense ratio?',
    'What is the exit load policy?',
    'What is the minimum SIP amount?',
    'What is the ELSS lock-in period?',
];

function WelcomeScreen({ namespace, onQuery }: { namespace: Namespace; onQuery: (q: string) => void }) {
    return (
        <div style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', padding: '40px 24px', gap: '24px' }}>
            <div style={{ textAlign: 'center' }}>
                <div style={{
                    width: 56, height: 56, borderRadius: '50%', margin: '0 auto 16px',
                    background: 'linear-gradient(135deg, var(--accent), #a78bfa)',
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    boxShadow: '0 0 40px var(--accent-glow)',
                }}>
                    <FlaskConical size={24} color="#fff" />
                </div>
                <h2 style={{ fontSize: '20px', fontWeight: 600, color: 'var(--text-primary)', marginBottom: '6px' }}>
                    {namespace.domain_id}
                </h2>
                <p style={{ fontSize: '14px', color: 'var(--text-muted)', maxWidth: '360px' }}>
                    Facts-only. No investment advice.
                </p>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px', maxWidth: '520px', width: '100%' }}>
                {EXAMPLE_QUERIES.map((q, i) => (
                    <button key={i} onClick={() => onQuery(q)} style={{
                        background: 'var(--bg-elevated)', border: '1px solid var(--border)',
                        borderRadius: 'var(--radius-lg)', padding: '12px 14px',
                        color: 'var(--text-secondary)', fontSize: '13px', cursor: 'pointer',
                        textAlign: 'left', lineHeight: 1.4, transition: 'all 0.15s',
                    }}
                        onMouseEnter={e => { e.currentTarget.style.background = 'var(--bg-active)'; e.currentTarget.style.color = 'var(--text-primary)'; e.currentTarget.style.borderColor = 'var(--border)'; }}
                        onMouseLeave={e => { e.currentTarget.style.background = 'var(--bg-elevated)'; e.currentTarget.style.color = 'var(--text-secondary)'; e.currentTarget.style.borderColor = 'var(--border)'; }}>
                        {q}
                    </button>
                ))}
            </div>
        </div>
    );
}

export default function ChatInterface({ namespace, chunkCount }: ChatInterfaceProps) {
    const [messages, setMessages] = useState<Message[]>([]);
    const [input, setInput] = useState('');
    const [streaming, setStreaming] = useState(false);
    const [deepMode, setDeepMode] = useState(false);
    const bottomRef = useRef<HTMLDivElement>(null);
    const textareaRef = useRef<HTMLTextAreaElement>(null);

    useEffect(() => {
        bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
    }, [messages]);

    // Reset when namespace changes
    useEffect(() => { setMessages([]); }, [namespace.domain_id]);

    const sendMessage = useCallback(async (text?: string) => {
        const query = (text ?? input).trim();
        if (!query || streaming) return;

        const finalQuery = deepMode ? `!deep ${query}` : query;
        setInput('');
        if (textareaRef.current) textareaRef.current.style.height = 'auto';

        const userMsg: Message = { id: Date.now().toString(), role: 'user', content: query };
        const assistantId = (Date.now() + 1).toString();
        const assistantMsg: Message = { id: assistantId, role: 'assistant', content: '', streaming: true };

        setMessages(prev => [...prev, userMsg, assistantMsg]);
        setStreaming(true);

        try {
            for await (const event of streamChat(finalQuery)) {
                if (event.type === 'token') {
                    setMessages(prev => prev.map(m =>
                        m.id === assistantId ? { ...m, content: m.content + event.content } : m
                    ));
                } else if (event.type === 'rlm_progress') {
                    setMessages(prev => prev.map(m =>
                        m.id === assistantId ? { ...m, rlm_status: event.status } : m
                    ));
                } else if (event.type === 'done') {
                    setMessages(prev => prev.map(m =>
                        m.id === assistantId ? {
                            ...m, streaming: false, rlm_status: undefined,
                            mode: event.mode, sources: event.sources, rlm_iterations: event.rlm_iterations,
                        } : m
                    ));
                } else if (event.type === 'error') {
                    setMessages(prev => prev.map(m =>
                        m.id === assistantId ? { ...m, streaming: false, content: `⚠️ ${event.message}` } : m
                    ));
                }
            }
        } catch (e: any) {
            setMessages(prev => prev.map(m =>
                m.id === assistantId ? { ...m, streaming: false, content: `⚠️ ${e.message}` } : m
            ));
        } finally {
            setStreaming(false);
        }
    }, [input, streaming, deepMode]);

    const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    };

    const autoResize = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
        setInput(e.target.value);
        const el = e.target;
        el.style.height = 'auto';
        el.style.height = Math.min(el.scrollHeight, 140) + 'px';
    };

    return (
        <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
            {/* Header */}
            <div style={{
                padding: '14px 24px', borderBottom: '1px solid var(--border-subtle)',
                display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                background: 'var(--bg-surface)',
            }}>
                <div>
                    <div style={{ fontWeight: 600, fontSize: '14px', color: 'var(--text-primary)' }}>{namespace.domain_id}</div>
                    <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>{chunkCount.toLocaleString()} chunks · {namespace.response_format}</div>
                </div>
                <button onClick={() => setMessages([])} style={{
                    display: 'flex', alignItems: 'center', gap: '6px', background: 'none', border: '1px solid var(--border)',
                    borderRadius: 'var(--radius-md)', padding: '6px 10px', color: 'var(--text-muted)', cursor: 'pointer', fontSize: '12px',
                    transition: 'all 0.12s',
                }}
                    onMouseEnter={e => { e.currentTarget.style.color = 'var(--text-primary)'; e.currentTarget.style.borderColor = 'var(--border)'; }}
                    onMouseLeave={e => { e.currentTarget.style.color = 'var(--text-muted)'; }}>
                    <RotateCcw size={12} /> Clear
                </button>
            </div>

            {/* Messages */}
            <div style={{ flex: 1, overflowY: 'auto', padding: '24px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
                {messages.length === 0
                    ? <WelcomeScreen namespace={namespace} onQuery={sendMessage} />
                    : messages.map(msg => <MessageBubble key={msg.id} message={msg} />)
                }
                <div ref={bottomRef} />
            </div>

            {/* Input */}
            <div style={{ padding: '16px 24px 20px', background: 'var(--bg-surface)', borderTop: '1px solid var(--border-subtle)' }}>
                <div style={{
                    display: 'flex', alignItems: 'flex-end', gap: '8px',
                    background: 'var(--bg-elevated)', border: '1px solid var(--border)',
                    borderRadius: 'var(--radius-xl)', padding: '10px 12px',
                    boxShadow: '0 0 0 1px transparent',
                    transition: 'border-color 0.15s',
                }}>
                    {/* Deep mode toggle */}
                    <button onClick={() => setDeepMode(!deepMode)} title={deepMode ? 'Deep mode ON — forces RLM' : 'Fast mode — auto-route'}
                        style={{
                            padding: '6px 10px', borderRadius: '20px', border: 'none', cursor: 'pointer',
                            background: deepMode ? 'var(--accent-subtle)' : 'transparent',
                            color: deepMode ? 'var(--accent)' : 'var(--text-muted)',
                            display: 'flex', alignItems: 'center', gap: '5px', fontSize: '12px',
                            fontWeight: 500, transition: 'all 0.15s', flexShrink: 0,
                        }}>
                        {deepMode ? <FlaskConical size={13} /> : <Zap size={13} />}
                        {deepMode ? 'Deep' : 'Fast'}
                    </button>

                    <textarea ref={textareaRef} value={input} onChange={autoResize} onKeyDown={handleKeyDown}
                        placeholder={deepMode ? 'Ask a complex question (deep analysis)…' : 'Ask about expense ratios, exit load, SIP amounts…'}
                        rows={1}
                        style={{
                            flex: 1, background: 'none', border: 'none', outline: 'none', resize: 'none',
                            color: 'var(--text-primary)', fontSize: '15px', lineHeight: '1.6',
                            fontFamily: 'inherit', padding: '4px 0', minHeight: '28px',
                        }} />

                    <button onClick={() => sendMessage()} disabled={!input.trim() || streaming}
                        style={{
                            width: 36, height: 36, borderRadius: '50%', border: 'none', cursor: 'pointer', flexShrink: 0,
                            background: input.trim() && !streaming ? 'var(--accent)' : 'var(--bg-active)',
                            color: input.trim() && !streaming ? '#fff' : 'var(--text-muted)',
                            display: 'flex', alignItems: 'center', justifyContent: 'center',
                            transition: 'all 0.15s',
                        }}>
                        {streaming ? <div className="spinner" style={{ width: 14, height: 14, borderTopColor: 'var(--accent)' }} /> : <Send size={15} />}
                    </button>
                </div>
                <div style={{ textAlign: 'center', fontSize: '11px', color: 'var(--text-muted)', marginTop: '8px' }}>
                    Facts-only · No investment advice · Powered by NexusQuery
                </div>
            </div>
        </div>
    );
}
