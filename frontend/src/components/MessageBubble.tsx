'use client';

import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { Source } from '@/lib/api';
import { SourceCards, ModeBadge } from './SourceCard';
import { User, Sparkles } from 'lucide-react';

export interface Message {
    id: string;
    role: 'user' | 'assistant';
    content: string;
    streaming?: boolean;
    mode?: 'rag' | 'rlm' | 'guidance';
    sources?: Source[];
    rlm_iterations?: number;
    rlm_status?: string;
}

interface MessageBubbleProps {
    message: Message;
}

export default function MessageBubble({ message }: MessageBubbleProps) {
    const isUser = message.role === 'user';

    if (isUser) {
        return (
            <div className="fade-in" style={{
                display: 'flex', justifyContent: 'flex-end',
                padding: '4px 0',
            }}>
                <div style={{
                    maxWidth: '70%', background: 'var(--bg-elevated)',
                    border: '1px solid var(--border)', borderRadius: 'var(--radius-lg) var(--radius-lg) 4px var(--radius-lg)',
                    padding: '12px 16px', color: 'var(--text-primary)', fontSize: '15px', lineHeight: 1.6,
                }}>
                    {message.content}
                </div>
            </div>
        );
    }

    return (
        <div className="fade-in" style={{ display: 'flex', gap: '12px', padding: '4px 0', alignItems: 'flex-start' }}>
            {/* Avatar */}
            <div style={{
                width: 32, height: 32, borderRadius: '50%', flexShrink: 0,
                background: 'linear-gradient(135deg, var(--accent), #a78bfa)',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                marginTop: '2px',
            }}>
                <Sparkles size={14} color="#fff" />
            </div>

            <div style={{ flex: 1, minWidth: 0 }}>
                {/* RLM progress indicator */}
                {message.streaming && message.rlm_status && (
                    <div style={{
                        display: 'flex', alignItems: 'center', gap: '8px',
                        fontSize: '12px', color: 'var(--rlm-color)', marginBottom: '8px',
                    }}>
                        <div className="spinner" style={{ borderTopColor: 'var(--rlm-color)' }} />
                        {message.rlm_status}
                    </div>
                )}

                {/* Response body */}
                {message.content ? (
                    <div style={{
                        background: 'var(--bg-surface)', border: '1px solid var(--border)',
                        borderRadius: '4px var(--radius-lg) var(--radius-lg) var(--radius-lg)',
                        padding: '14px 16px',
                    }}>
                        <div className={`prose ${message.streaming && !message.rlm_status ? 'typing-cursor' : ''}`}>
                            <ReactMarkdown remarkPlugins={[remarkGfm]}>
                                {message.content}
                            </ReactMarkdown>
                        </div>

                        {/* Footer: mode badge + sources */}
                        {!message.streaming && (
                            <div style={{ marginTop: '12px', borderTop: '1px solid var(--border-subtle)', paddingTop: '10px' }}>
                                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: message.sources?.length ? '8px' : '0' }}>
                                    {message.mode && <ModeBadge mode={message.mode} iterations={message.rlm_iterations} />}
                                </div>
                                {message.sources && <SourceCards sources={message.sources} />}
                            </div>
                        )}
                    </div>
                ) : (
                    /* Pure loading state */
                    <div style={{
                        background: 'var(--bg-surface)', border: '1px solid var(--border)',
                        borderRadius: '4px var(--radius-lg) var(--radius-lg) var(--radius-lg)',
                        padding: '14px 16px', display: 'flex', alignItems: 'center', gap: '8px',
                        color: 'var(--text-muted)', fontSize: '14px',
                    }}>
                        <div className="spinner" />
                        Thinking…
                    </div>
                )}
            </div>
        </div>
    );
}
