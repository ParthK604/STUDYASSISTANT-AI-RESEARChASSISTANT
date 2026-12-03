# StudyAI — Autonomous AI Research Assistant

An autonomous research assistant powered by a **LangGraph ReAct agent** that reasons across multiple tools — web search, document retrieval, and calculation — to answer complex research queries with sourced, grounded responses.

Not a chatbot. An agent that thinks, decides which tools to use, executes them, observes the results, and iterates until it has a confident answer.

---

## What It Does

User asks a research question → Agent reasons about what tools to call → Executes tools in a loop → Synthesises findings → Returns a sourced answer

```
"Compare normalization techniques in DBMS and find recent research on it"

Agent thinks: I need my own notes (RAG) AND recent papers (web search)
Agent acts:   1. RAG tool     → retrieves DBMS notes from uploaded docs
              2. Tavily tool  → searches recent research papers
              3. Synthesises both sources
Agent returns: Structured answer with citations
```

---

## Architecture

```
[Next.js Frontend]
      |
      | REST API calls
      |
[FastAPI Backend]
      |
      ├── LangGraph ReAct Agent
      │         |
      │    ┌────┴────────────────┐
      │    ↓                     ↓
      │  RAG Tool           Tavily Tool
      │  (own docs)         (web search)
      │    ↓                     ↓
      │  Pinecone           Real-time web
      │  vector search      results
      │    └────┬────────────────┘
      │         ↓
      │    Groq LLM (llama3)
      │    generates final answer
      │
      ├── MongoDB (chat history, user sessions)
      ├── Redis (response caching)
      └── Guardrails (input/output validation)
```

### The ReAct Loop

```
Thought: What do I need to answer this?
Action:  Call RAG tool / Tavily / Calculator
Observe: Here is what the tool returned
Thought: Do I have enough? Or search more?
...repeat until confident...
Action:  Generate final answer
```

Max iterations: 5 (hard stop prevents infinite loops)

---

## Key Features

- **ReAct Agent** — reasons and acts in a loop, not a linear chain
- **Multi-tool orchestration** — RAG, web search, calculator; agent decides which to call
- **Document ingestion** — supports PDF, DOCX, TXT, CSV, Excel
- **Guardrails** — input validation blocks harmful/off-topic queries; output filter ensures grounded responses
- **Redis caching** — avoids redundant LLM and Tavily API calls for similar queries
- **Persistent chat history** — MongoDB stores sessions per user
- **User isolation** — Clerk auth + namespaced Pinecone ensures users only access their own documents

---

## Tech Stack

| Layer | Technology |
|---|---|
| Agent Orchestration | LangGraph |
| LLM | Groq (qwen/qwen3.6-27b) |
| Embeddings | Sentence Transformers (qwen) |
| Vector Store | Pinecone |
| Web Search Tool | Tavily API |
| Backend | FastAPI |
| Frontend | Next.js, React |
| Database | MongoDB |
| Caching | Redis |
| Auth | Clerk |
| Containerization | Docker, Docker Compose |

---

## Project Structure

```
studyagent/
│
├── backend/
│   └── app/
│       ├── api/
│       │   ├── chat.py          # POST /chat — main agent endpoint
│       │   ├── upload.py        # POST /upload — document ingestion
│       │   └── auth.py          # Auth middleware (Clerk)
│       │
│       ├── graph/
│       │   ├── state.py         # LangGraph state schema (TypedDict)
│       │   ├── graph.py         # StateGraph definition and edges
│       │   ├── nodes.py         # agent_node, tool_node, guardrail_node
│       │   └── router.py        # Conditional edge logic — tool vs end
│       │
│       ├── tools/
│       │   ├── rag_tool.py      # RAG retrieval as a LangChain tool
│       │   ├── tavily_tool.py   # Tavily web search tool
│       │   ├── calculator_tool.py
│       │   └── tool_registry.py # Registers all tools for the agent
│       │
│       ├── rag/
│       │   ├── loaders.py       # PDF, DOCX, TXT, CSV, Excel loaders
│       │   ├── splitter.py      # RecursiveCharacterTextSplitter
│       │   ├── embeddings.py    # Sentence Transformers embeddings
│       │   ├── vectorstore.py   # Pinecone client and namespace logic
│       │   ├── retriever.py     # Semantic similarity retrieval
│       │   └── ingest.py        # Full ingestion pipeline
│       │
│       ├── database/
│       │   ├── mongodb.py       # MongoDB connection and queries
│       │   ├── chromadb.py      # Local vector store (dev fallback)
│       │   └── models.py        # Pydantic schemas
│       │
│       ├── llm/
│       │   ├── groq.py          # Groq LLM client
│       │   └── prompts.py       # System prompts and templates
│       │
│       ├── guardrails/
│       │   ├── validators.py    # Input validation — blocks harmful queries
│       │   └── output_filter.py # Output validation — ensures grounded response
│       │
│       ├── services/
│       │   ├── upload_service.py
│       │   ├── chat_service.py
│       │   └── agent_service.py # Orchestrates the LangGraph agent run
│       │
│       ├── config.py            # All env vars via Pydantic settings
│       └── main.py              # FastAPI app entry, CORS, routes
│
├── frontend/
│   ├── app/                     # Next.js app router pages
│   ├── components/              # React components
│   └── lib/                     # API call helpers
│
├── docker-compose.yml           # Redis + backend services
├── requirements.txt
├── .env
└── README.md
```

---

## Setup and Running

### Prerequisites
- Python 3.10+
- Node.js v18+
- Docker and Docker Compose
- Accounts: Groq, Pinecone, Tavily, MongoDB Atlas, Clerk

### 1. Clone the repo

```bash
git clone <your-repo-url>
cd studyagent
```

### 2. Environment variables

Create `.env` in root —

```
GROQ_API_KEY=
PINECONE_API_KEY=
PINECONE_INDEX_NAME=
TAVILY_API_KEY=
MONGODB_URI=
CLERK_SECRET_KEY=
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=
REDIS_URL=redis://localhost:6379
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=
```

### 3. Start Redis via Docker

```bash
docker-compose up -d
```

### 4. Run Backend

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 5. Run Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/upload` | Upload and ingest document into Pinecone |
| POST | `/chat` | Run agent with user query, returns streamed response |
| GET | `/documents` | List user's uploaded documents |
| DELETE | `/document/{id}` | Remove document and its vectors |

---

## Document Ingestion Pipeline

```
User uploads PDF / DOCX / TXT / CSV / Excel
        ↓
FastAPI receives file
        ↓
Appropriate loader extracts raw text
        ↓
RecursiveCharacterTextSplitter
500 token chunks, 50 token overlap
        ↓
all-MiniLM-L6-v2 generates embeddings
        ↓
Pinecone stores vectors
namespace: {clerk_id}_{doc_id}
        ↓
MongoDB stores document metadata
{filename, uploadedAt, pineconeNamespace}
```

---

## Guardrails

**Input validation** — checks for empty or oversized queries and uses the Groq guard model
to reject unsafe requests and attempts to override instructions.

**Output validation** — checks that the response is non-empty and within the length limit,
then asks the Groq guard model to screen it for unsafe assistance. Rejected requests and
responses receive a safe fallback message. This check is a safety filter; it does not
guarantee factual grounding or enforce an agent iteration limit.

---

## Redis Caching

Similar queries within a session return cached responses instantly without hitting the Groq or Tavily APIs —

Cache keys include the user ID, normalized question, and document namespace/context.
The namespace can be supplied as `document_namespace` in `/query`; it defaults to
`user_documents`. Cache entries expire after one hour by default, configurable with
`CACHE_TTL_SECONDS`.

Reduces API costs and latency significantly for repeated or similar queries.

---

## Why LangGraph over plain LangChain?

LangChain handles linear chains — input flows through fixed steps sequentially.

LangGraph handles stateful graphs — the agent loops back, observes tool results, and decides dynamically whether to call another tool or generate a final answer. For a ReAct agent that needs to iterate across multiple tools, LangGraph is the correct abstraction. A linear chain cannot handle dynamic branching.

---

Built by **Parth Kamath** —  Computer Engineering, TSEC Mumbai
GitHub: github.com/ParthK604
