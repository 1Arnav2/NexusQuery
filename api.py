"""
api.py — FastAPI backend for NexusQuery
Exposes the NexusAgent as HTTP endpoints with SSE streaming for chat.

Run with:  uvicorn api:app --reload --port 8000
"""

import asyncio
import json
import os
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from nexusquery.core.agent import NexusAgent
from nexusquery.core.namespace_manager import NamespaceManager

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = FastAPI(title="NexusQuery API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:3001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# One agent instance per session (stateful: tracks active namespace + history)
_agent = NexusAgent()
_ns_manager = NamespaceManager()

# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------

class CreateNamespaceRequest(BaseModel):
    domain_id: str
    persona: str
    response_format: str = "concise"
    description: str = ""

class LoadNamespaceRequest(BaseModel):
    domain_id: str

class ChatRequest(BaseModel):
    message: str
    stream: bool = True

class IngestUrlRequest(BaseModel):
    url: str

# ---------------------------------------------------------------------------
# Namespace endpoints
# ---------------------------------------------------------------------------

@app.get("/api/namespaces")
def list_namespaces():
    return {"namespaces": _ns_manager.list_namespaces()}


@app.post("/api/namespaces")
def create_namespace(req: CreateNamespaceRequest):
    try:
        config = _agent.create_namespace(
            domain_id=req.domain_id,
            persona=req.persona,
            response_format=req.response_format,
            description=req.description,
        )
        return {"status": "created", "config": config}
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.post("/api/namespaces/load")
def load_namespace(req: LoadNamespaceRequest):
    try:
        config = _agent.load_namespace(req.domain_id)
        chunk_count = _agent._vs.collection_count(req.domain_id)
        return {"status": "loaded", "config": config, "chunk_count": chunk_count}
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Namespace '{req.domain_id}' not found")


@app.get("/api/namespaces/active")
def get_active_namespace():
    config = _agent.active_config
    if not config:
        return {"active": None}
    chunk_count = _agent._vs.collection_count(config["domain_id"])
    return {"active": config, "chunk_count": chunk_count}


@app.delete("/api/namespaces/{domain_id}")
def delete_namespace(domain_id: str):
    try:
        _agent.delete_namespace(domain_id)
        return {"status": "deleted"}
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))

# ---------------------------------------------------------------------------
# Ingest endpoints
# ---------------------------------------------------------------------------

@app.post("/api/ingest/url")
async def ingest_url(req: IngestUrlRequest):
    try:
        count = await asyncio.get_event_loop().run_in_executor(
            None, lambda: _agent.ingest_source(req.url)
        )
        return {"status": "ok", "chunks_ingested": count, "source": req.url}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/ingest/file")
async def ingest_file(file: UploadFile = File(...)):
    # Save upload to temp location
    upload_dir = Path("data/uploads")
    upload_dir.mkdir(parents=True, exist_ok=True)
    dest = upload_dir / file.filename

    with open(dest, "wb") as f:
        content = await file.read()
        f.write(content)

    try:
        count = await asyncio.get_event_loop().run_in_executor(
            None, lambda: _agent.ingest_source(str(dest))
        )
        return {"status": "ok", "chunks_ingested": count, "source": file.filename}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

# ---------------------------------------------------------------------------
# Chat endpoint — SSE streaming
# ---------------------------------------------------------------------------

@app.post("/api/chat")
async def chat(req: ChatRequest):
    if not _agent.active_config:
        raise HTTPException(status_code=400, detail="No namespace loaded. Load a namespace first.")

    async def event_stream():
        result_container = {}
        error_container = {}

        def run_query():
            try:
                rlm_events = []

                def on_rlm_iteration(iteration: int, status: str):
                    rlm_events.append({"iteration": iteration, "status": status})

                result = _agent.query(
                    user_input=req.message,
                    on_rlm_iteration=on_rlm_iteration,
                )
                result_container["result"] = result
                result_container["rlm_events"] = rlm_events
            except Exception as e:
                error_container["error"] = str(e)

        # Run in thread to avoid blocking event loop
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, run_query)

        if "error" in error_container:
            yield f"data: {json.dumps({'type': 'error', 'message': error_container['error']})}\n\n"
            return

        result = result_container["result"]
        rlm_events = result_container.get("rlm_events", [])

        # Stream RLM progress events first
        for evt in rlm_events:
            yield f"data: {json.dumps({'type': 'rlm_progress', **evt})}\n\n"
            await asyncio.sleep(0)

        # Stream the answer word by word
        words = result.answer.split(" ")
        for i, word in enumerate(words):
            chunk = word + (" " if i < len(words) - 1 else "")
            yield f"data: {json.dumps({'type': 'token', 'content': chunk})}\n\n"
            await asyncio.sleep(0.015)  # ~65 words/sec — feels like real streaming

        # Send metadata at the end
        yield f"data: {json.dumps({'type': 'done', 'mode': result.mode, 'confidence': result.confidence, 'sources': result.sources, 'rlm_iterations': result.rlm_iterations})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@app.get("/api/health")
def health():
    return {"status": "ok", "active_namespace": _agent.active_config}
