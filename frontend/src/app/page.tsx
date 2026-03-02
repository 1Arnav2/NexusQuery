'use client';

import { useState, useEffect } from 'react';
import Sidebar from '@/components/Sidebar';
import ChatInterface from '@/components/ChatInterface';
import IngestModal from '@/components/IngestModal';
import CreateNamespaceModal from '@/components/CreateNamespaceModal';
import { Namespace, getActiveNamespace, loadNamespace } from '@/lib/api';
import { Layers } from 'lucide-react';

export default function Home() {
  const [activeNamespace, setActiveNamespace] = useState<Namespace | null>(null);
  const [chunkCount, setChunkCount] = useState(0);
  const [showIngest, setShowIngest] = useState(false);
  const [showCreate, setShowCreate] = useState(false);

  // Try to restore active namespace on mount
  useEffect(() => {
    getActiveNamespace().then(({ active, chunk_count }) => {
      if (active) { setActiveNamespace(active); setChunkCount(chunk_count ?? 0); }
    }).catch(() => { });
  }, []);

  const handleNamespaceChange = async (ns: Namespace) => {
    try {
      const { chunk_count } = await loadNamespace(ns.domain_id);
      setActiveNamespace(ns);
      setChunkCount(chunk_count);
    } catch { }
  };

  const handleIngestSuccess = (chunks: number) => {
    setChunkCount(prev => prev + chunks);
  };

  return (
    <div style={{ display: 'flex', height: '100vh', background: 'var(--bg-base)', overflow: 'hidden' }}>
      <Sidebar
        activeNamespace={activeNamespace}
        onNamespaceChange={handleNamespaceChange}
        onNewNamespace={() => setShowCreate(true)}
        onIngest={() => setShowIngest(true)}
      />

      <main style={{ flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0, background: 'var(--bg-base)' }}>
        {activeNamespace ? (
          <ChatInterface namespace={activeNamespace} chunkCount={chunkCount} />
        ) : (
          <EmptyState onCreate={() => setShowCreate(true)} />
        )}
      </main>

      {showIngest && (
        <IngestModal
          onClose={() => setShowIngest(false)}
          onSuccess={handleIngestSuccess}
        />
      )}
      {showCreate && (
        <CreateNamespaceModal
          onClose={() => setShowCreate(false)}
          onCreated={ns => { setActiveNamespace(ns); setChunkCount(0); }}
        />
      )}
    </div>
  );
}

function EmptyState({ onCreate }: { onCreate: () => void }) {
  return (
    <div style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: '20px', padding: '40px' }}>
      <div style={{
        width: 72, height: 72, borderRadius: '20px',
        background: 'linear-gradient(135deg, var(--accent), #a78bfa)',
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        boxShadow: '0 0 60px var(--accent-glow)',
      }}>
        <Layers size={32} color="#fff" />
      </div>
      <div style={{ textAlign: 'center', maxWidth: '400px' }}>
        <h1 style={{ fontSize: '28px', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '8px' }}>NexusQuery</h1>
        <p style={{ color: 'var(--text-muted)', fontSize: '15px', lineHeight: 1.6 }}>
          Your AI-powered domain expert. Load a namespace from the sidebar or create a new one to get started.
        </p>
      </div>
      <button onClick={onCreate} style={{
        padding: '12px 28px', borderRadius: 'var(--radius-lg)', border: 'none',
        background: 'var(--accent)', color: '#fff', fontSize: '15px', fontWeight: 600,
        cursor: 'pointer', transition: 'all 0.15s',
        boxShadow: '0 4px 20px var(--accent-glow)',
      }}
        onMouseEnter={e => { e.currentTarget.style.background = 'var(--accent-hover)'; e.currentTarget.style.transform = 'translateY(-1px)'; }}
        onMouseLeave={e => { e.currentTarget.style.background = 'var(--accent)'; e.currentTarget.style.transform = 'translateY(0)'; }}>
        Create namespace
      </button>
      <p style={{ fontSize: '12px', color: 'var(--text-muted)' }}>Facts-only · No investment advice · 80/20 RAG-RLM</p>
    </div>
  );
}
