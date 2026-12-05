# mAI-Brain

**English** | [한국어](README.ko.md)

**A domain-focused RAG chatbot framework.** Turn your documents into an AI assistant with an admin UI, then embed it on any website.

> Answers can be in any language: set `RESPONSE_LANGUAGE` (`en`, `ko`, `auto`, ...). The admin UI and built-in prompt templates are still in Korean; UI translation is on the roadmap.

## Features

- **Ingestion**: PDF, EPUB, TXT, MD and CSV out of the box; DOCX, DOC, HWP, XLSX, XLS and web URLs with the `doc-parsers` extra; OCR for scanned files (tesseract, surya)
- **Retrieval**: hybrid dense + sparse search, query expansion, bge reranker, configurable chunking profiles
- **Generation**: five answer modes (fact lookup, summary, column writing, reasoning, creative), inline citations, session memory
- **Cross-document reasoning**: splits a question into sub-queries and reports where sources agree or conflict
- **Knowledge graph**: extracts entities and relations from your documents
- **Workspaces**: separate collections and system prompts per document set
- **Evaluation and feedback**: measure RAG quality with Q&A sets, collect answer feedback
- **Agent tools**: web search, document summary, charts, file export
- **Embedding**: web widget and JS SDK for customer-facing chatbots, API-key protected `/api/v1`
- **Multiple providers**: switch LLMs (DeepSeek, Ollama, any OpenAI-compatible API) and embeddings (OpenAI, Jina, Cohere, Ollama, bge-m3) from the admin UI, with fallback
- **Vector stores**: Qdrant (default), Chroma, PGVector

## Architecture

```mermaid
flowchart LR
    UI[Next.js admin UI and chat] --> API
    W[Web widget / JS SDK] --> API
    EXT[External apps /api/v1] --> API
    subgraph API[FastAPI backend]
        ING[Ingestion<br/>parsers, OCR, chunking, embeddings]
        Q[Query and generation<br/>query expansion, hybrid search, reranker, LLM]
    end
    ING --> VDB[(Qdrant / Chroma / PGVector)]
    Q --> VDB
    Q --> LLM[LLM providers]
```

| Component | Technology |
|-----------|------------|
| Frontend | Next.js 16 (static export) + nginx |
| Backend | FastAPI, Python 3.11+ |
| Vector DB | Qdrant (default), Chroma, PGVector |
| Deployment | Docker Compose |

## Quick start

```bash
cp .env.example .env      # add your LLM and embedding API keys
ADMIN_PASSWORD=choose-a-password make demo
```

`make demo` starts the stack and uploads the documents in `examples/sample-docs`.
Open `http://localhost:3000`, sign in as the admin, and ask something like
"How many remote days per week are allowed?"

To start without sample data, run `make up` (or `docker compose up -d --build`) and upload documents from the admin UI.

More in the [documentation site](https://nalutbae.github.io/mAI-Brain/) (Korean for now): [Quick start](docs/quickstart.md) · [Installation](docs/installation.md) · [Configuration reference](docs/configuration.md) · [Production checklist](docs/operations/deployment.md)

## Access control

| Endpoint | Who can call it |
|----------|-----------------|
| `/api/chat`, `/api/chat/stream` | Signed-in users, widget tokens, or anyone when `PUBLIC_CHAT_ENABLED=true` |
| `GET /api/service-chat/config`, `/api/widget/{id}/token` | Public |
| Sessions and context (own sessions only; admins see all), feedback submission, voice, cross-reasoning, agent files | Signed-in users |
| Feedback list and stats | Admins |
| Documents, workspaces, chunking, evaluation, knowledge graph, settings, prompts | Read: signed-in users. Write: admins |
| Widget management, API keys, user management | Admins |
| `/api/v1/*` | `X-API-Key` header |

Interactive API docs are served at `http://localhost:3000/scalar`.

## Contributing and security

- How to contribute: [CONTRIBUTING.md](CONTRIBUTING.md)
- Reporting vulnerabilities and production checklist: [SECURITY.md](SECURITY.md)
- Release notes: [CHANGELOG.md](CHANGELOG.md)

## License

[MIT](LICENSE)
