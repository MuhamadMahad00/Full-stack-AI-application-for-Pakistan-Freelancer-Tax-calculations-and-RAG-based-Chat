import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Any
from contextlib import asynccontextmanager

# Local imports
try:
    from rag_pipeline import get_qa_chain
    from logging_db import log_chat_entry, get_chat_history
except ImportError:
    # Fallback for when running directly without package structure
    pass

# --- Global State ---
qa_chain = None
qa_chain_loading = False
qa_chain_error = None

def get_or_load_qa_chain():
    """Lazy load the QA chain on first use"""
    global qa_chain, qa_chain_loading, qa_chain_error
    
    if qa_chain is not None:
        return qa_chain
    
    if qa_chain_loading:
        return None  # Still loading
    
    qa_chain_loading = True
    qa_chain_error = None # Reset error
    try:
        print("Loading RAG Chain...")
        qa_chain = get_qa_chain()
        print("RAG Chain loaded successfully.")
        return qa_chain
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"Warning: Failed to load RAG Chain: {e}")
        qa_chain_error = str(e)
        return None
    finally:
        qa_chain_loading = False

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup - don't block here, load lazily
    print("Server starting up...")
    yield
    # Shutdown
    print("Shutting down gracefully...")

app = FastAPI(title="Pakistan Freelancer Tax AI", lifespan=lifespan)

# --- CORS ---
origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Models ---
class ChatRequest(BaseModel):
    question: str

class SourceDoc(BaseModel):
    source_file: str
    page: int
    snippet: str

class ChatResponse(BaseModel):
    answer: str
    sources: List[SourceDoc]

class TaxCalcRequest(BaseModel):
    monthly_income: float
    is_freelancer: bool = False
    foreign_income: bool = False
    filer: bool = True

class TaxCalcResponse(BaseModel):
    annual_income: float
    taxable_income: float
    tax_payable: float
    filing_required: bool
    message: str
    metadata: Optional[dict] = None

class ExplanationRequest(BaseModel):
    income_data: TaxCalcRequest
    user_context: Optional[str] = ""

class DisputeRequest(BaseModel):
    dispute_text: str
    user_profile: Optional[dict] = {}

# --- Global Chains ---
chains = {
    "qa": None,
    "explain": None,
    "dispute": None
}
chain_loading = False

def get_chain(chain_type="qa"):
    global chains, chain_loading
    
    if chains[chain_type]:
        return chains[chain_type]
    
    # Simple locking mechanism
    if chain_loading: return None
    
    chain_loading = True
    try:
        print(f"Loading {chain_type} chain...")
        if chain_type == "qa":
            chains["qa"] = get_qa_chain()
        elif chain_type == "explain":
            from rag_pipeline import get_explanation_chain
            chains["explain"] = get_explanation_chain()
        elif chain_type == "dispute":
            from rag_pipeline import get_dispute_chain
            chains["dispute"] = get_dispute_chain()
        print(f"{chain_type} chain loaded.")
        return chains[chain_type]
    except Exception as e:
        print(f"Error loading {chain_type} chain: {e}")
        return None
    finally:
        chain_loading = False

# --- Endpoints ---

@app.get("/")
def read_root():
    return {"message": "Welcome to Pakistan Freelancer Tax AI API"}

@app.get("/health")
def health_check():
    return {
        "status": "ok", 
        "rag_ready": chains["qa"] is not None,
        "explain_ready": chains["explain"] is not None
    }

@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    question = request.question
    answer = "I'm currently unable to process your request due to a system limit or error."
    raw_sources = []
    
    chain = get_chain("qa")
    if chain:
        try:
            res = chain.invoke({"query": question})
            answer = res.get("result", "")
            source_docs = res.get("source_documents", [])
            for doc in source_docs:
                raw_sources.append({
                    "source_file": doc.metadata.get("source", "unknown"),
                    "page": doc.metadata.get("page", 0),
                    "snippet": doc.page_content[:200]
                })
        except Exception as e:
            answer = f"AI Error: {str(e)}"
    else:
        answer = "AI service is loading. Please try again."

    await log_chat_entry(question, answer, raw_sources)
    pydantic_sources = [SourceDoc(**s) for s in raw_sources]
    return ChatResponse(answer=answer, sources=pydantic_sources)

@app.get("/history")
async def history_endpoint():
    return await get_chat_history()

def calculate_tax_logic(annual: float, freelancer: bool, foreign: bool, filer: bool) -> dict:
    """ Returns dictionary with tax amount, message, and rich metadata """
    
    meta = {
        "tax_year": "2024-2025",
        "regime": "Normal Business",
        "slab_applied": "0",
        "rate": "0%",
        "fixed_tax": 0
    }
    
    if freelancer and foreign:
        tax = annual * 0.01
        meta.update({
            "regime": "PSEB Export Scheme",
            "rate": "1%",
            "reason": "Freelancer claiming foreign income export benefit"
        })
        return {
            "tax": tax,
            "msg": "Freelancer Export Income (assumed PSEB 1% fixed rate).",
            "metadata": meta
        }

    # Business Slabs 2024
    tax = 0.0
    msg = "Standard Business Rates applied."
    
    if annual <= 600000:
        tax = 0
        meta["slab_applied"] = "Up to 600k"
        meta["rate"] = "0%"
    elif annual <= 1200000:
        tax = (annual - 600000) * 0.15
        meta["slab_applied"] = "600k - 1.2M"
        meta["rate"] = "15% of excess over 600k"
    elif annual <= 1600000:
        tax = 90000 + (annual - 1200000) * 0.20
        meta["slab_applied"] = "1.2M - 1.6M"
        meta["rate"] = "90k + 20% of excess over 1.2M"
        meta["fixed_tax"] = 90000
    elif annual <= 2400000:
        tax = 170000 + (annual - 1600000) * 0.25
        meta["slab_applied"] = "1.6M - 2.4M"
        meta["rate"] = "170k + 25% of excess over 1.6M"
        meta["fixed_tax"] = 170000
    elif annual <= 3000000:
        tax = 370000 + (annual - 2400000) * 0.30
        meta["slab_applied"] = "2.4M - 3.0M"
        meta["rate"] = "370k + 30% of excess over 2.4M"
        meta["fixed_tax"] = 370000
    elif annual <= 4000000:
        tax = 550000 + (annual - 3000000) * 0.35
        meta["slab_applied"] = "3.0M - 4.0M"
        meta["rate"] = "550k + 35% of excess over 3.0M"
        meta["fixed_tax"] = 550000
    else:
        tax = 900000 + (annual - 4000000) * 0.35
        meta["slab_applied"] = "Above 4.0M"
        meta["rate"] = "900k + 35% of excess over 4.0M"
        meta["fixed_tax"] = 900000
        
    if not filer:
        msg += " (Warning: Non-Filer status may incur extra WHT/penalties)"
        meta["filer_status"] = "Non-Filer (Penalties Apply)"
        
    return {
        "tax": tax,
        "msg": msg,
        "metadata": meta
    }

@app.post("/tax-calc", response_model=TaxCalcResponse)
def tax_calc_endpoint(req: TaxCalcRequest):
    annual = req.monthly_income * 12
    res = calculate_tax_logic(annual, req.is_freelancer, req.foreign_income, req.filer)
    
    return TaxCalcResponse(
        annual_income=annual,
        taxable_income=annual,
        tax_payable=res["tax"],
        filing_required=(annual > 600000),
        message=res["msg"],
        metadata=res["metadata"]
    )

@app.post("/tax-explain")
async def tax_explain_endpoint(req: ExplanationRequest):
    annual = req.income_data.monthly_income * 12
    calc_res = calculate_tax_logic(
        annual, 
        req.income_data.is_freelancer, 
        req.income_data.foreign_income, 
        req.income_data.filer
    )
    
    chain = get_chain("explain")
    explanation = {}
    sources = []
    
    if chain:
        try:
            # The Wrapper handles retrieval and fallback internally
            query = f"Pakistan tax rate for {calc_res['metadata']['regime']} income {annual} PKR"
            
            res = chain.invoke({
                "query": query,
                "meta": calc_res["metadata"]
            })
            
            explanation = res.get("result", {})
            raw_docs = res.get("source_documents", [])
            
            for doc in raw_docs:
                sources.append({
                    "source_file": doc.metadata.get("source", "unknown"),
                    "page": doc.metadata.get("page", 0),
                    "snippet": doc.page_content[:150]
                })
        except Exception as e:
            print(f"Explain Error: {e}")
            import traceback
            traceback.print_exc()
            explanation = {"summary": "Error generating explanation.", "legal_basis": []}

    return {
        "calculation": {
            "annual_income": annual,
            "tax_payable": calc_res["tax"],
            "metadata": calc_res["metadata"]
        },
        "explanation": explanation,
        "sources": sources
    }

@app.post("/tax-dispute")
async def tax_dispute_endpoint(req: DisputeRequest):
    chain = get_chain("dispute")
    result = {}
    
    if chain:
        try:
            # The Wrapper handles retrieval and fallback internally
            res = chain.invoke({
                "dispute_text": req.dispute_text,
                "user_profile": req.user_profile
            })
            
            result = res.get("result", {})
            # We could also extract sources here if needed
            
        except Exception as e:
            print(f"Dispute Error: {e}")
            import traceback
            traceback.print_exc()
            result = {"error": str(e)}
            
    return {
        "result": result,
        "sources": [] 
    }
