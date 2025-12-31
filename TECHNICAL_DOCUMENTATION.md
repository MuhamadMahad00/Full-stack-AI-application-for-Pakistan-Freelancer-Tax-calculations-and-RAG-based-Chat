# Pakistan Freelancer Tax AI - Technical Documentation

## 1. System Architecture

The application follows a standard **Client-Server-Database** architecture with an additional **RAG (Retrieval-Augmented Generation)** Orchestration layer.

### High-Level Diagram
```mermaid
graph TD
    Client[React Frontend] <-->|JSON/HTTP| API[FastAPI Backend]
    API <-->|LCEL Chains| RAG[LangChain RAG Pipeline]
    RAG <-->|Query| VectorDB[ChromaDB]
    RAG <-->|Generate| LLM[Google Gemini 2.5/1.5]
    API <-->|Log/Fetch| DB[MongoDB]
```

### Components
1.  **Frontend**: React (Vite) Single Page Application.
2.  **Backend API**: FastAPI (Python) web server.
3.  **Vector Store**: ChromaDB (Local, Persistent) storing 1024-dimension embeddings of Tax PDFs.
4.  **Database**: MongoDB (Local) storing chat interactions.
5.  **LLM Provider**: Google Generative AI (Gemini).

---

## 2. Backend Code Walkthrough (`langchain/`)

### `main.py`
The entry point of the server.
-   **Lazy Loading**: Initializes `qa_chain` only on first request to speed up startup time.
-   **Endpoints**:
    -   `POST /chat`: Simple RAG chat. Connects to `qa_chain`.
    -   `POST /tax-calc`: Deterministic Python logic for tax calculation.
    -   `POST /tax-explain`: Hybrid. Runs deterministic calc first, then feeds metadata + RAG retrieval to `explain_chain`.
    -   `POST /tax-dispute`: Runs `dispute_chain`.
-   **Logging**: Calls `log_chat_entry` (asynchronous) to save chats to Mongo.

### `rag_pipeline.py`
Contains the **LangChain** logic. This is the "brain" of the AI.
-   **`get_qa_chain()`**:
    -   Loads `Chroma` vector store.
    -   Uses `gemini-2.5-flash` with `temperature=0.3` for factual answers.
    -   Returns a custom wrapper that handles 429 errors gracefully.
-   **`get_explanation_chain()`**:
    -   Uses `JsonOutputParser` to enforce strict JSON structure from the LLM.
    -   **Dual-Model Architecture**: Tries `gemini-2.5-flash` first. Catches `404` or `429` errors and falls back to `gemini-1.5-flash`.
    -   System Prompt: "You are a Senior Tax Consultant...".
-   **`get_dispute_chain()`**:
    -   Similar dual-model setup.
    -   Outputs complex JSON with `draft_letter`, `guidance`, and `classification`.

### `embed_tax_docs.py`
The ingestion script.
-   **Loader**: `pypdf.PdfReader`.
-   **Splitter**: `RecursiveCharacterTextSplitter` (chunk_size=1000, overlap=150).
-   **Embedder**: `GoogleGenerativeAIEmbeddings` (`models/text-embedding-004`).
-   **Action**: Reads all PDFs in `./tax_docs`, splits them, embeds them, and saves to `./tax_vector_db`.

### `logging_db.py`
MongoDB connector.
-   **Design**: Safe, non-blocking. If MongoDB is down, it simply catches the exception and prints a warning, preventing the main app from crashing.
-   **Schema**:
    ```json
    {
      "question": "string",
      "answer": "string",
      "sources": [{"file": "...", "page": 1, "snippet": "..."}],
      "timestamp": "ISODate"
    }
    ```

---

## 3. Frontend Walkthrough (`tax-frontend/`)

### `src/App.jsx`
The main monolithic component (kept simple for this MVP).
-   **State Management**: `useState` for chat messages, tax inputs, and active tabs.
-   **API Integration**: All axios calls are abstracted in `api.js` (implied, though defined inside components in some early versions, `App.jsx` imports them).
-   **UI Logic**:
    -   **Chat**: Render loop for messages.
    -   **Tax Panel**: Controlled inputs. "Explain with AI" toggle switches between simple `/tax-calc` and `/tax-explain` endpoints.
    -   **Dispute Panel**: Input text area -> calls `/tax-dispute` -> renders JSON result as a structured Card + Draft Letter.

---

## 4. API Documentation

### `POST /chat`
**Request**:
```json
{ "question": "What is the tax rate for software export?" }
```
**Response**:
```json
{
  "answer": "The tax rate is 1% final tax...",
  "sources": [{ "source_file": "ITO_2001.pdf", "page": 154, "snippet": "..." }]
}
```

### `POST /tax-calc`
**Request**:
```json
{
  "monthly_income": 500000,
  "is_freelancer": true,
  "foreign_income": true,
  "filer": true
}
```
**Response**:
```json
{
  "annual_income": 6000000,
  "tax_payable": 60000,
  "metadata": { "rate": "1%", "regime": "PSEB Export Scheme" }
}
```

### `POST /tax-explain`
**Request**: Same as `/tax-calc`.
**Response**: Computed tax + AI Explanation.
```json
{
  "calculation": { ... },
  "explanation": {
    "summary": "You qualify for the 1% reduced rate...",
    "legal_basis": [ { "section": "154A", "quote_snippet": "..." } ]
  }
}
```

---

## 5. Deployment & Configuration

### Environment Variables (`.env`)
| Variable | Description | Default |
|----------|-------------|---------|
| `GOOGLE_API_KEY` | **Required**. Gemini API Key. | None |
| `MONGO_URI` | MongoDB Connection String. | `mongodb://localhost:27017` |
| `DB_NAME` | Database Name. | `tax_ai_db` |

### Python Dependencies
Stored in `requirements.txt`.
Key versions:
-   `langchain-google-genai`: Connects to Gemini.
-   `chromadb`: Vector store.
-   `fastapi`: Web framework.

### React Dependencies
Stored in `package.json`.
Key libraries:
-   `vite`: Build tool.
-   `axios`: HTTP client.
-   `react-icons`: Icon pack (handled gracefully if missing).

---

## 6. Algorithms & Logic

### Tax Calculation Logic (Deterministic)
Located in `main.py -> calculate_tax_logic`.
1.  **Freelancer Check**: If `freelancer + foreign_income`, apply flat **1%**.
2.  **Salary/Business Check**: If not foreign export, apply **2024 Progressive Tax Slabs**.
    -   Calculates pure progressive tax (e.g., `Fixed + (Income - Floor) * %`).
3.  **Non-Filer**: Adds warning metadata (but does not calculate WHT penalties in this version).

### RAG Retrieval Algorithm
1.  **Query Transformation**: Backend takes user question as-is.
2.  **Embedding**: Transforms query to 768/1024-dim vector.
3.  **Similarity Search**: Finds top **2 (k=2)** closest chunks in `ChromaDB`. We use a low `k` to save context window tokens and focus on precision.
4.  **Context Injection**: The retrieved text chunks are stuck into the System Prompt `{context}` variable.
5.  **Generation**: LLM answers based *only* on the provided context.
