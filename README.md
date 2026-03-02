# NexusQuery 🔍
### Universal Dynamic RAG Framework — Mutual Fund Advisor Edition

A unified AI querying system with **80/20 RAG-RLM split**, namespace isolation, and agentic reasoning. Boot up a domain, feed it your docs, and get expert-level answers.

---

## Quick Start

```powershell
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure your API key (already done if cloned with .env)
copy .env.example .env
# Edit .env → set GEMINI_API_KEY

# 3. Run NexusQuery
python main.py
```

---

## Usage

On launch, NexusQuery shows a boot-up wizard:
- **Load existing namespace** — jump straight to querying
- **Create new namespace** — define persona, format, and feed documents (PDF / TXT / URL)

### In-Session Commands

| Command | Description |
|---|---|
| `!deep <query>` | Force RLM (recursive deep reasoning) |
| `!switch <domain_id>` | Swap to a different namespace |
| `!list` | Show all available namespaces |
| `!info` | Show current namespace config |
| `!ingest <path_or_url>` | Add more documents to current namespace |
| `!exit` | Quit |

---

## Architecture

```
User Query
    │
    ▼
Persona Engine (system prompt from namespace config)
    │
    ▼
RAG Engine — retrieves top-5 chunks from ChromaDB (namespace-isolated)
    │
    ▼
Confidence Router
    ├── HIGH confidence → return RAG answer  (80% path)
    └── LOW confidence  → RLM Engine        (20% path)
                              │
                              ▼
                         Recursive Loop (Search → Verify → Refine)
                         Max depth: 3 iterations
```

---

## File Structure

```
RLM/
├── .env                    ← your API keys
├── requirements.txt
├── main.py                 ← CLI entry point
├── nexusquery/
│   └── core/
│       ├── agent.py              ← orchestrator
│       ├── confidence_router.py  ← 80/20 decision
│       ├── document_ingester.py  ← PDF/TXT/URL → chunks
│       ├── namespace_manager.py  ← domain CRUD + persistence
│       ├── persona_engine.py     ← system prompt builder
│       ├── rag_engine.py         ← standard retrieval
│       ├── rlm_engine.py         ← recursive reasoning
│       └── vector_store.py       ← ChromaDB wrapper
├── data/
│   ├── chroma_db/          ← auto-created
│   ├── namespaces/         ← auto-created
│   └── samples/            ← demo data
└── tests/
```

---

## Supported Document Sources
- **PDF** — local file path (uses `pypdf`, optionally LlamaParse)
- **TXT / MD** — plain text files
- **URL** — fetches and extracts article/page content

---

## The 80/20 Reasoning Logic

1. **RAG** — retrieve top-5 chunks, generate answer + confidence score
2. **Confidence Check** — LLM self-assesses: `high` or `low`
3. **RLM Trigger** — if `low`, spawns sub-queries, walks document sections recursively, summarizes until answer found
4. Use `!deep` prefix to manually force RLM at any time
