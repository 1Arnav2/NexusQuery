// src/lib/api.ts
// API client for NexusQuery FastAPI backend

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8080';


export interface Namespace {
    domain_id: string;
    persona: string;
    response_format: string;
    description: string;
    document_count: number;
    created_at: string;
}

export interface Source {
    source: string;
    type?: string;
}

export interface ChatDoneEvent {
    type: 'done';
    mode: 'rag' | 'rlm' | 'guidance';
    confidence: string;
    sources: Source[];
    rlm_iterations: number;
}

export type StreamEvent =
    | { type: 'token'; content: string }
    | { type: 'rlm_progress'; iteration: number; status: string }
    | { type: 'error'; message: string }
    | ChatDoneEvent;

// Namespaces
export async function listNamespaces(): Promise<Namespace[]> {
    const res = await fetch(`${API_BASE}/api/namespaces`);
    const data = await res.json();
    return data.namespaces;
}

export async function createNamespace(payload: {
    domain_id: string;
    persona: string;
    response_format: string;
    description?: string;
}): Promise<{ config: Namespace }> {
    const res = await fetch(`${API_BASE}/api/namespaces`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error((await res.json()).detail);
    return res.json();
}

export async function loadNamespace(domain_id: string): Promise<{ config: Namespace; chunk_count: number }> {
    const res = await fetch(`${API_BASE}/api/namespaces/load`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ domain_id }),
    });
    if (!res.ok) throw new Error((await res.json()).detail);
    return res.json();
}

export async function getActiveNamespace(): Promise<{ active: Namespace | null; chunk_count?: number }> {
    const res = await fetch(`${API_BASE}/api/namespaces/active`);
    return res.json();
}

export async function deleteNamespace(domain_id: string): Promise<void> {
    await fetch(`${API_BASE}/api/namespaces/${domain_id}`, { method: 'DELETE' });
}

// Ingest
export async function ingestUrl(url: string): Promise<{ chunks_ingested: number }> {
    const res = await fetch(`${API_BASE}/api/ingest/url`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url }),
    });
    if (!res.ok) throw new Error((await res.json()).detail);
    return res.json();
}

export async function ingestFile(file: File): Promise<{ chunks_ingested: number }> {
    const form = new FormData();
    form.append('file', file);
    const res = await fetch(`${API_BASE}/api/ingest/file`, {
        method: 'POST',
        body: form,
    });
    if (!res.ok) throw new Error((await res.json()).detail);
    return res.json();
}

// Chat with SSE streaming
export async function* streamChat(message: string): AsyncGenerator<StreamEvent> {
    const res = await fetch(`${API_BASE}/api/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message, stream: true }),
    });

    if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || 'Chat failed');
    }

    const reader = res.body!.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() ?? '';

        for (const line of lines) {
            if (line.startsWith('data: ')) {
                try {
                    const event = JSON.parse(line.slice(6)) as StreamEvent;
                    yield event;
                } catch {
                    // Skip malformed lines
                }
            }
        }
    }
}
