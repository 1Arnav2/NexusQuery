'use client';

import { useState } from 'react';
import { X, Loader2 } from 'lucide-react';
import { createNamespace, loadNamespace, Namespace } from '@/lib/api';

interface CreateNamespaceModalProps {
    onClose: () => void;
    onCreated: (ns: Namespace) => void;
}

const FORMAT_OPTIONS = [
    { value: 'concise', label: '🎯 Concise', desc: '≤3 sentences, facts-only' },
    { value: 'financial', label: '📊 Financial', desc: 'Structured, with disclaimers' },
    { value: 'detailed', label: '📝 Detailed', desc: 'Comprehensive explanations' },
];

export default function CreateNamespaceModal({ onClose, onCreated }: CreateNamespaceModalProps) {
    const [domainId, setDomainId] = useState('');
    const [persona, setPersona] = useState('');
    const [format, setFormat] = useState('concise');
    const [description, setDescription] = useState('');
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');

    const handleCreate = async () => {
        if (!domainId.trim() || !persona.trim()) {
            setError('Domain ID and persona are required.');
            return;
        }
        setLoading(true); setError('');
        try {
            await createNamespace({ domain_id: domainId.trim(), persona: persona.trim(), response_format: format, description });
            const { config } = await loadNamespace(domainId.trim()) as any;
            onCreated(config);
            onClose();
        } catch (e: any) {
            setError(e.message);
        } finally {
            setLoading(false);
        }
    };

    const inputStyle = {
        width: '100%', background: 'var(--bg-surface)', border: '1px solid var(--border)',
        borderRadius: 'var(--radius-md)', padding: '10px 12px', color: 'var(--text-primary)',
        fontSize: '14px', outline: 'none', resize: 'vertical' as const,
        fontFamily: 'inherit',
    };

    return (
        <div style={{
            position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.7)', backdropFilter: 'blur(4px)',
            display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 50,
        }} onClick={onClose}>
            <div className="fade-in" onClick={e => e.stopPropagation()} style={{
                width: '100%', maxWidth: '500px', background: 'var(--bg-elevated)',
                border: '1px solid var(--border)', borderRadius: 'var(--radius-xl)',
                padding: '24px', boxShadow: '0 25px 60px rgba(0,0,0,0.5)',
            }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }}>
                    <div>
                        <h2 style={{ fontSize: '16px', fontWeight: 600 }}>Create Namespace</h2>
                        <p style={{ fontSize: '13px', color: 'var(--text-muted)', marginTop: '2px' }}>Configure a new domain expert</p>
                    </div>
                    <button onClick={onClose} style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)' }}>
                        <X size={18} />
                    </button>
                </div>

                <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
                    <div>
                        <label style={{ fontSize: '12px', fontWeight: 500, color: 'var(--text-muted)', display: 'block', marginBottom: '6px' }}>DOMAIN ID</label>
                        <input value={domainId} onChange={e => setDomainId(e.target.value.toLowerCase().replace(/\s+/g, '_'))}
                            placeholder="e.g. mf_facts_v1" style={inputStyle} />
                    </div>

                    <div>
                        <label style={{ fontSize: '12px', fontWeight: 500, color: 'var(--text-muted)', display: 'block', marginBottom: '6px' }}>PERSONA</label>
                        <textarea value={persona} onChange={e => setPersona(e.target.value)}
                            placeholder="Describe the assistant's role, tone, and restrictions..."
                            rows={3} style={inputStyle} />
                    </div>

                    <div>
                        <label style={{ fontSize: '12px', fontWeight: 500, color: 'var(--text-muted)', display: 'block', marginBottom: '6px' }}>RESPONSE FORMAT</label>
                        <div style={{ display: 'flex', gap: '6px' }}>
                            {FORMAT_OPTIONS.map(opt => (
                                <button key={opt.value} onClick={() => setFormat(opt.value)} style={{
                                    flex: 1, background: format === opt.value ? 'var(--accent-subtle)' : 'var(--bg-surface)',
                                    border: `1px solid ${format === opt.value ? 'rgba(124,106,247,0.4)' : 'var(--border)'}`,
                                    borderRadius: 'var(--radius-md)', padding: '8px 6px', cursor: 'pointer',
                                    textAlign: 'center', transition: 'all 0.12s',
                                }}>
                                    <div style={{ fontSize: '13px', fontWeight: 500, color: format === opt.value ? 'var(--accent)' : 'var(--text-secondary)' }}>{opt.label}</div>
                                    <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginTop: '2px' }}>{opt.desc}</div>
                                </button>
                            ))}
                        </div>
                    </div>

                    <div>
                        <label style={{ fontSize: '12px', fontWeight: 500, color: 'var(--text-muted)', display: 'block', marginBottom: '6px' }}>DESCRIPTION <span style={{ fontWeight: 400 }}>(optional)</span></label>
                        <input value={description} onChange={e => setDescription(e.target.value)}
                            placeholder="Brief description of this namespace" style={inputStyle} />
                    </div>
                </div>

                {error && <div style={{ marginTop: '10px', color: 'var(--error)', fontSize: '13px' }}>{error}</div>}

                <div style={{ marginTop: '20px', display: 'flex', justifyContent: 'flex-end', gap: '8px' }}>
                    <button onClick={onClose} style={{
                        padding: '9px 16px', borderRadius: 'var(--radius-md)', border: '1px solid var(--border)',
                        background: 'transparent', color: 'var(--text-secondary)', fontSize: '14px', cursor: 'pointer',
                    }}>Cancel</button>
                    <button onClick={handleCreate} disabled={loading} style={{
                        padding: '9px 20px', borderRadius: 'var(--radius-md)', border: 'none',
                        background: 'var(--accent)', color: '#fff', fontSize: '14px', fontWeight: 500,
                        cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '6px',
                    }}>
                        {loading ? <><Loader2 size={15} style={{ animation: 'spin-ring 0.7s linear infinite' }} /> Creating…</> : 'Create namespace'}
                    </button>
                </div>
            </div>
        </div>
    );
}
