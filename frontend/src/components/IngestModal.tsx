'use client';

import { useState } from 'react';
import { X, Upload, Link, Loader2, CheckCircle2 } from 'lucide-react';
import { ingestFile, ingestUrl } from '@/lib/api';

interface IngestModalProps {
    onClose: () => void;
    onSuccess: (chunks: number) => void;
}

type Tab = 'file' | 'url';

export default function IngestModal({ onClose, onSuccess }: IngestModalProps) {
    const [tab, setTab] = useState<Tab>('file');
    const [url, setUrl] = useState('');
    const [files, setFiles] = useState<File[]>([]);
    const [loading, setLoading] = useState(false);
    const [done, setDone] = useState<number | null>(null);
    const [error, setError] = useState('');
    const [dragOver, setDragOver] = useState(false);

    const handleFile = async () => {
        if (!files.length) return;
        setLoading(true); setError('');
        let total = 0;
        try {
            for (const file of files) {
                const res = await ingestFile(file);
                total += res.chunks_ingested;
            }
            setDone(total);
            setTimeout(() => { onSuccess(total); onClose(); }, 1400);
        } catch (e: any) { setError(e.message); }
        finally { setLoading(false); }
    };

    const handleUrl = async () => {
        if (!url.trim()) return;
        setLoading(true); setError('');
        try {
            const res = await ingestUrl(url.trim());
            setDone(res.chunks_ingested);
            setTimeout(() => { onSuccess(res.chunks_ingested); onClose(); }, 1400);
        } catch (e: any) { setError(e.message); }
        finally { setLoading(false); }
    };

    const onDrop = (e: React.DragEvent) => {
        e.preventDefault(); setDragOver(false);
        const dropped = Array.from(e.dataTransfer.files);
        setFiles(prev => [...prev, ...dropped]);
    };

    return (
        <div style={{
            position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.7)', backdropFilter: 'blur(4px)',
            display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 50,
        }} onClick={onClose}>
            <div className="fade-in" onClick={e => e.stopPropagation()} style={{
                width: '100%', maxWidth: '460px', background: 'var(--bg-elevated)',
                border: '1px solid var(--border)', borderRadius: 'var(--radius-xl)',
                padding: '24px', boxShadow: '0 25px 60px rgba(0,0,0,0.5)',
            }}>
                {/* Header */}
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }}>
                    <div>
                        <h2 style={{ fontSize: '16px', fontWeight: 600, color: 'var(--text-primary)' }}>Add Documents</h2>
                        <p style={{ fontSize: '13px', color: 'var(--text-muted)', marginTop: '2px' }}>Ingest PDFs, text files, or URLs</p>
                    </div>
                    <button onClick={onClose} style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)', padding: '4px', borderRadius: '6px' }}>
                        <X size={18} />
                    </button>
                </div>

                {/* Tabs */}
                <div style={{ display: 'flex', gap: '4px', marginBottom: '18px', background: 'var(--bg-surface)', borderRadius: 'var(--radius-md)', padding: '3px' }}>
                    {(['file', 'url'] as Tab[]).map(t => (
                        <button key={t} onClick={() => setTab(t)} style={{
                            flex: 1, padding: '7px', borderRadius: '7px', border: 'none', cursor: 'pointer', fontSize: '13px', fontWeight: 500,
                            background: tab === t ? 'var(--bg-elevated)' : 'transparent',
                            color: tab === t ? 'var(--text-primary)' : 'var(--text-muted)',
                            transition: 'all 0.15s',
                        }}>
                            {t === 'file' ? '📄 File upload' : '🔗 URL'}
                        </button>
                    ))}
                </div>

                {tab === 'file' && (
                    <div>
                        <div
                            onDrop={onDrop} onDragOver={e => { e.preventDefault(); setDragOver(true); }}
                            onDragLeave={() => setDragOver(false)}
                            onClick={() => document.getElementById('file-input')?.click()}
                            style={{
                                border: `2px dashed ${dragOver ? 'var(--accent)' : 'var(--border)'}`,
                                borderRadius: 'var(--radius-lg)', padding: '32px', textAlign: 'center',
                                cursor: 'pointer', transition: 'all 0.15s',
                                background: dragOver ? 'var(--accent-subtle)' : 'var(--bg-surface)',
                            }}>
                            <Upload size={24} color={dragOver ? 'var(--accent)' : 'var(--text-muted)'} style={{ margin: '0 auto 10px' }} />
                            <div style={{ fontSize: '14px', color: 'var(--text-secondary)' }}>
                                Drop files here or <span style={{ color: 'var(--accent)' }}>browse</span>
                            </div>
                            <div style={{ fontSize: '12px', color: 'var(--text-muted)', marginTop: '4px' }}>PDF, TXT</div>
                            <input id="file-input" type="file" multiple accept=".pdf,.txt" style={{ display: 'none' }}
                                onChange={e => setFiles(prev => [...prev, ...Array.from(e.target.files ?? [])])} />
                        </div>
                        {files.length > 0 && (
                            <div style={{ marginTop: '10px', display: 'flex', flexDirection: 'column', gap: '4px' }}>
                                {files.map((f, i) => (
                                    <div key={i} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', background: 'var(--bg-surface)', borderRadius: '8px', padding: '7px 10px' }}>
                                        <span style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>{f.name}</span>
                                        <button onClick={() => setFiles(files.filter((_, j) => j !== i))} style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)' }}>
                                            <X size={13} />
                                        </button>
                                    </div>
                                ))}
                            </div>
                        )}
                    </div>
                )}

                {tab === 'url' && (
                    <div style={{ display: 'flex', gap: '8px' }}>
                        <input value={url} onChange={e => setUrl(e.target.value)}
                            placeholder="https://example.com/document"
                            style={{
                                flex: 1, background: 'var(--bg-surface)', border: '1px solid var(--border)',
                                borderRadius: 'var(--radius-md)', padding: '10px 12px', color: 'var(--text-primary)',
                                fontSize: '14px', outline: 'none',
                            }} />
                    </div>
                )}

                {error && <div style={{ marginTop: '10px', color: 'var(--error)', fontSize: '13px' }}>{error}</div>}

                {/* Footer */}
                <div style={{ marginTop: '18px', display: 'flex', justifyContent: 'flex-end', gap: '8px' }}>
                    <button onClick={onClose} style={{
                        padding: '9px 16px', borderRadius: 'var(--radius-md)', border: '1px solid var(--border)',
                        background: 'transparent', color: 'var(--text-secondary)', fontSize: '14px', cursor: 'pointer',
                    }}>Cancel</button>
                    <button onClick={tab === 'file' ? handleFile : handleUrl} disabled={loading || !!done}
                        style={{
                            padding: '9px 20px', borderRadius: 'var(--radius-md)', border: 'none',
                            background: done ? 'var(--success)' : 'var(--accent)', color: '#fff',
                            fontSize: '14px', fontWeight: 500, cursor: loading ? 'wait' : 'pointer',
                            display: 'flex', alignItems: 'center', gap: '6px', transition: 'background 0.2s',
                        }}>
                        {done ? <><CheckCircle2 size={15} /> {done} chunks ingested!</>
                            : loading ? <><Loader2 size={15} style={{ animation: 'spin-ring 0.7s linear infinite' }} /> Ingesting…</>
                                : 'Ingest'}
                    </button>
                </div>
            </div>
        </div>
    );
}
