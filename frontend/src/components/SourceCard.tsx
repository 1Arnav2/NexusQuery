'use client';

import { Source } from '@/lib/api';
import { ExternalLink, FileText, Globe } from 'lucide-react';

interface SourceCardProps {
    sources: Source[];
}

export function SourceCards({ sources }: SourceCardProps) {
    if (!sources || sources.length === 0) return null;

    return (
        <div style={{ marginTop: '12px', display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
            <div style={{ width: '100%', fontSize: '11px', color: 'var(--text-muted)', fontWeight: 500, textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: '2px' }}>
                Sources
            </div>
            {sources.map((src, i) => {
                const isUrl = src.source.startsWith('http');
                const label = isUrl
                    ? new URL(src.source).hostname
                    : src.source.split(/[\\/]/).pop() ?? src.source;

                return (
                    <a key={i}
                        href={isUrl ? src.source : undefined}
                        target={isUrl ? '_blank' : undefined}
                        rel="noopener noreferrer"
                        style={{
                            display: 'inline-flex', alignItems: 'center', gap: '5px',
                            background: 'var(--bg-elevated)', border: '1px solid var(--border)',
                            borderRadius: '20px', padding: '3px 10px 3px 7px',
                            fontSize: '12px', color: 'var(--text-secondary)',
                            textDecoration: 'none', cursor: isUrl ? 'pointer' : 'default',
                            transition: 'all 0.12s',
                            maxWidth: '200px',
                        }}
                        onMouseEnter={e => {
                            if (isUrl) {
                                e.currentTarget.style.background = 'var(--accent-subtle)';
                                e.currentTarget.style.color = 'var(--accent)';
                                e.currentTarget.style.borderColor = 'rgba(124,106,247,0.3)';
                            }
                        }}
                        onMouseLeave={e => {
                            e.currentTarget.style.background = 'var(--bg-elevated)';
                            e.currentTarget.style.color = 'var(--text-secondary)';
                            e.currentTarget.style.borderColor = 'var(--border)';
                        }}
                    >
                        {isUrl
                            ? <Globe size={11} style={{ flexShrink: 0 }} />
                            : <FileText size={11} style={{ flexShrink: 0 }} />
                        }
                        <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                            {label}
                        </span>
                        {isUrl && <ExternalLink size={10} style={{ flexShrink: 0, opacity: 0.6 }} />}
                    </a>
                );
            })}
        </div>
    );
}

interface ModeBadgeProps {
    mode: 'rag' | 'rlm' | 'guidance';
    iterations?: number;
}

export function ModeBadge({ mode, iterations }: ModeBadgeProps) {
    const config = {
        rag: { label: '⚡ Fast', color: 'var(--rag-color)', bg: 'rgba(56, 189, 248, 0.1)' },
        rlm: { label: `🔬 Deep${iterations && iterations > 1 ? ` · ${iterations} iter` : ''}`, color: 'var(--rlm-color)', bg: 'rgba(167, 139, 250, 0.12)' },
        guidance: { label: '💡 Info', color: 'var(--text-secondary)', bg: 'var(--bg-elevated)' },
    };
    const c = config[mode];

    return (
        <span style={{
            display: 'inline-flex', alignItems: 'center',
            padding: '2px 8px', borderRadius: '10px',
            fontSize: '11px', fontWeight: 500,
            background: c.bg, color: c.color,
            border: `1px solid ${c.color}30`,
        }}>
            {c.label}
        </span>
    );
}
