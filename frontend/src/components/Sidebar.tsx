'use client';

import { useState, useEffect } from 'react';
import { Plus, MessageSquare, Database, Trash2, ChevronRight, Layers } from 'lucide-react';
import { listNamespaces, loadNamespace, deleteNamespace, Namespace } from '@/lib/api';

interface SidebarProps {
    activeNamespace: Namespace | null;
    onNamespaceChange: (ns: Namespace) => void;
    onNewNamespace: () => void;
    onIngest: () => void;
}

export default function Sidebar({ activeNamespace, onNamespaceChange, onNewNamespace, onIngest }: SidebarProps) {
    const [namespaces, setNamespaces] = useState<Namespace[]>([]);
    const [loading, setLoading] = useState(false);

    const fetchNamespaces = async () => {
        try {
            const data = await listNamespaces();
            setNamespaces(data);
        } catch { }
    };

    useEffect(() => { fetchNamespaces(); }, []);

    const handleLoad = async (ns: Namespace) => {
        setLoading(true);
        try {
            await loadNamespace(ns.domain_id);
            onNamespaceChange(ns);
        } catch { } finally {
            setLoading(false);
        }
    };

    const handleDelete = async (e: React.MouseEvent, domain_id: string) => {
        e.stopPropagation();
        if (!confirm(`Delete namespace "${domain_id}"?`)) return;
        await deleteNamespace(domain_id);
        fetchNamespaces();
        if (activeNamespace?.domain_id === domain_id) onNamespaceChange(null as any);
    };

    return (
        <aside style={{
            width: '260px',
            flexShrink: 0,
            background: 'var(--bg-surface)',
            borderRight: '1px solid var(--border-subtle)',
            display: 'flex',
            flexDirection: 'column',
            height: '100%',
        }}>
            {/* Logo */}
            <div style={{ padding: '20px 20px 12px', borderBottom: '1px solid var(--border-subtle)' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                    <div style={{
                        width: 32, height: 32, borderRadius: '8px',
                        background: 'linear-gradient(135deg, var(--accent), #a78bfa)',
                        display: 'flex', alignItems: 'center', justifyContent: 'center',
                    }}>
                        <Layers size={16} color="#fff" />
                    </div>
                    <div>
                        <div style={{ fontWeight: 600, fontSize: '14px', color: 'var(--text-primary)' }}>NexusQuery</div>
                        <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>RAG · RLM · 80/20</div>
                    </div>
                </div>
            </div>

            {/* Actions */}
            <div style={{ padding: '12px 12px 8px' }}>
                <button onClick={onNewNamespace} style={{
                    width: '100%', display: 'flex', alignItems: 'center', gap: '8px',
                    background: 'var(--accent-subtle)', border: '1px dashed rgba(124,106,247,0.3)',
                    borderRadius: 'var(--radius-md)', padding: '9px 12px',
                    color: 'var(--accent)', fontSize: '13px', fontWeight: 500, cursor: 'pointer',
                    transition: 'all 0.15s ease',
                }}
                    onMouseEnter={e => (e.currentTarget.style.background = 'rgba(124,106,247,0.2)')}
                    onMouseLeave={e => (e.currentTarget.style.background = 'var(--accent-subtle)')}>
                    <Plus size={14} />
                    New namespace
                </button>
            </div>

            {/* Namespace list */}
            <div style={{ flex: 1, overflowY: 'auto', padding: '0 12px' }}>
                <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.08em', padding: '8px 4px 6px' }}>
                    Namespaces
                </div>
                {namespaces.length === 0 && (
                    <div style={{ color: 'var(--text-muted)', fontSize: '13px', padding: '12px 4px' }}>
                        No namespaces yet
                    </div>
                )}
                {namespaces.map(ns => {
                    const isActive = activeNamespace?.domain_id === ns.domain_id;
                    return (
                        <div key={ns.domain_id}
                            onClick={() => handleLoad(ns)}
                            style={{
                                display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                                padding: '9px 10px', borderRadius: 'var(--radius-md)',
                                cursor: 'pointer', marginBottom: '2px',
                                background: isActive ? 'var(--bg-active)' : 'transparent',
                                border: `1px solid ${isActive ? 'var(--border)' : 'transparent'}`,
                                transition: 'all 0.12s ease',
                            }}
                            onMouseEnter={e => { if (!isActive) e.currentTarget.style.background = 'var(--bg-hover)'; }}
                            onMouseLeave={e => { if (!isActive) e.currentTarget.style.background = 'transparent'; }}
                        >
                            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flex: 1, minWidth: 0 }}>
                                <MessageSquare size={13} color={isActive ? 'var(--accent)' : 'var(--text-muted)'} />
                                <div style={{ minWidth: 0 }}>
                                    <div style={{
                                        fontSize: '13px', fontWeight: isActive ? 500 : 400,
                                        color: isActive ? 'var(--text-primary)' : 'var(--text-secondary)',
                                        overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
                                    }}>
                                        {ns.domain_id}
                                    </div>
                                    <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                                        {ns.document_count} chunks
                                    </div>
                                </div>
                            </div>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                                {isActive && <ChevronRight size={12} color="var(--accent)" />}
                                <button onClick={e => handleDelete(e, ns.domain_id)} style={{
                                    background: 'none', border: 'none', cursor: 'pointer',
                                    color: 'var(--text-muted)', padding: '2px', borderRadius: '4px',
                                    display: 'flex', opacity: 0.6, transition: 'opacity 0.12s',
                                }}
                                    onMouseEnter={e => (e.currentTarget.style.opacity = '1')}
                                    onMouseLeave={e => (e.currentTarget.style.opacity = '0.6')}>
                                    <Trash2 size={11} />
                                </button>
                            </div>
                        </div>
                    );
                })}
            </div>

            {/* Ingest button */}
            {activeNamespace && (
                <div style={{ padding: '12px', borderTop: '1px solid var(--border-subtle)' }}>
                    <button onClick={onIngest} style={{
                        width: '100%', display: 'flex', alignItems: 'center', gap: '8px',
                        background: 'var(--bg-elevated)', border: '1px solid var(--border)',
                        borderRadius: 'var(--radius-md)', padding: '9px 12px',
                        color: 'var(--text-secondary)', fontSize: '13px', cursor: 'pointer',
                        transition: 'all 0.15s', fontWeight: 400,
                    }}
                        onMouseEnter={e => { e.currentTarget.style.background = 'var(--bg-active)'; e.currentTarget.style.color = 'var(--text-primary)'; }}
                        onMouseLeave={e => { e.currentTarget.style.background = 'var(--bg-elevated)'; e.currentTarget.style.color = 'var(--text-secondary)'; }}>
                        <Database size={13} />
                        Add documents
                    </button>
                </div>
            )}
        </aside>
    );
}
