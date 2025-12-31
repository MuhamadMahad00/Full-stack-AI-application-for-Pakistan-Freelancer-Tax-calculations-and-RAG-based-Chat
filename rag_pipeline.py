import os
from dotenv import load_dotenv

load_dotenv()

VECTOR_DB_DIR = "./tax_vector_db"
COLLECTION_NAME = "tax_docs"

def get_qa_chain():
    # Heavy imports inside function
    from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
    from langchain_chroma import Chroma
    from langchain_core.prompts import PromptTemplate
    from langchain_core.output_parsers import StrOutputParser
    from langchain_core.runnables import RunnablePassthrough

    # 1. Load Embeddings - Using the model that we verified has quota
    embeddings = GoogleGenerativeAIEmbeddings(
        model="models/text-embedding-004",
        google_api_key=os.getenv("GOOGLE_API_KEY")
    )

    # 2. Load Chroma
    vectorstore = Chroma(
        persist_directory=VECTOR_DB_DIR,
        embedding_function=embeddings,
        collection_name=COLLECTION_NAME
    )

    # 3. Retriever - Reduced k toSave Tokens/Quota
    retriever = vectorstore.as_retriever(search_kwargs={"k": 2})

    # 4. LLM
    llm = ChatGoogleGenerativeAI(
        model="gemini-2.5-flash",
        temperature=0.3,
        google_api_key=os.getenv("GOOGLE_API_KEY")
    )
    
    # 5. Prompt and Chain
    template = """Answer the question based only on the following context:
    {context}

    Question: {question}
    """
    prompt = PromptTemplate.from_template(template)
    
    def format_docs(docs):
        return "\n\n".join(doc.page_content for doc in docs)

    rag_chain = (
        {"context": retriever | format_docs, "question": RunnablePassthrough()}
        | prompt
        | llm
        | StrOutputParser()
    )
    
    class QAChainWrapper:
        def __init__(self, chain, retriever):
            self.chain = chain
            self.retriever = retriever
            
        def invoke(self, inputs):
            question = inputs.get("query", inputs.get("question", ""))
            try:
                answer = self.chain.invoke(question)
                source_docs = self.retriever.invoke(question)
                return {
                    "result": answer,
                    "source_documents": source_docs
                }
            except Exception as e:
                err_msg = str(e)
                if "429" in err_msg:
                    return {
                        "result": "Rate limit reached (429). Your Google API free tier has a limit on requests per minute. Please wait 60 seconds and try again.",
                        "source_documents": []
                    }
                raise e
    
    return QAChainWrapper(rag_chain, retriever)

def get_explanation_chain():
    from langchain_google_genai import ChatGoogleGenerativeAI
    from langchain_core.prompts import PromptTemplate
    from langchain_core.output_parsers import JsonOutputParser
    from langchain_core.pydantic_v1 import BaseModel, Field
    from typing import List

    # Re-use existing components? Better to re-instantiate or refactor. 
    # For now, independent chain to avoid global state issues.
    qa_wrapper = get_qa_chain() 
    retriever = qa_wrapper.retriever # Reuse initialized retriever/vectorstore

    # Primary Model (User Requested)
    llm_primary = ChatGoogleGenerativeAI(
        model="gemini-2.5-flash",
        temperature=0.2, # Lower temp for explanation
        google_api_key=os.getenv("GOOGLE_API_KEY")
    )
    
    # Fallback Model (Stable)
    llm_fallback = ChatGoogleGenerativeAI(
        model="gemini-1.5-flash-001",
        temperature=0.2,
        google_api_key=os.getenv("GOOGLE_API_KEY")
    )

    class LegalCitation(BaseModel):
        section: str = Field(description="The specific legal section or clause")
        quote_snippet: str = Field(description="Exact short quote from the text")
        source_pdf: str = Field(description="Name of the source PDF")
        page: int = Field(description="Page number")

    class ExplanationOutput(BaseModel):
        summary: str = Field(description="A concise summary of why this tax applies")
        step_by_step: List[str] = Field(description="Logical steps of the calculation")
        legal_basis: List[LegalCitation] = Field(description="List of legal citations backing the calculation")

    parser = JsonOutputParser(pydantic_object=ExplanationOutput)

    template = """You are a Senior Tax Consultant for Pakistan Law. 
    Analyze the provided Tax Calculation Metadata and Context to explain the tax liability.

    CRITICAL RULES:
    1. NEVER change the numbers provided in the 'Calculation Metadata'.
    2. Use the 'Context' (retrieved laws) ONLY to provide legal backing/citations.
    3. If the user is a freelancer/PSEB, confirm if they qualify for reduced rates (1% or 0.25%).
    4. Provide clear, logical steps.

    Calculation Metadata:
    {meta}

    Context:
    {context}

    Output structured JSON:
    {format_instructions}
    """

    prompt = PromptTemplate(
        template=template,
        input_variables=["meta", "context"],
        partial_variables={"format_instructions": parser.get_format_instructions()}
    )

    # Create two identical chains with different models
    chain_primary = prompt | llm_primary | parser
    chain_fallback = prompt | llm_fallback | parser
    
    # We return a wrapper that matches what get_chain expects (invoke/retriever)
    class ExplanationChainWrapper:
        def __init__(self, primary, fallback, retriever):
            self.primary = primary
            self.fallback = fallback
            self.retriever = retriever
        
        def invoke(self, inputs):
            # inputs will have 'meta' and 'query' (for retriever)
            query = inputs.get("query", "Pakistan tax laws")
            meta = inputs.get("meta", {})
            
            docs = self.retriever.invoke(query)
            context_str = "\n\n".join(d.page_content for d in docs)
            
            input_payload = {"meta": str(meta), "context": context_str}
            
            try:
                print("Trying primary model (gemini-2.5-flash)...")
                res = self.primary.invoke(input_payload)
            except Exception as e:
                if "404" in str(e) or "NOT_FOUND" in str(e):
                    print("Primary model failed (404), switching to fallback (gemini-1.5-flash)...")
                    res = self.fallback.invoke(input_payload)
                else:
                    raise e # Re-raise other errors
            
            # Formulate sources from docs
            source_docs = docs # Pass through for frontend
            return {
                "result": res, # Structured JSON
                "source_documents": source_docs
            }
            
    return ExplanationChainWrapper(chain_primary, chain_fallback, retriever)

def get_dispute_chain():
    from langchain_google_genai import ChatGoogleGenerativeAI
    from langchain_core.prompts import PromptTemplate
    from langchain_core.output_parsers import JsonOutputParser
    from langchain_core.pydantic_v1 import BaseModel, Field
    from typing import List, Optional

    qa_wrapper = get_qa_chain()
    retriever = qa_wrapper.retriever

    # Primary Model (User Requested)
    llm_primary = ChatGoogleGenerativeAI(
        model="gemini-2.5-flash",
        temperature=0.4,
        google_api_key=os.getenv("GOOGLE_API_KEY")
    )
    
    # Fallback Model (Stable)
    llm_fallback = ChatGoogleGenerativeAI(
        model="gemini-1.5-flash-001",
        temperature=0.4,
        google_api_key=os.getenv("GOOGLE_API_KEY")
    )

    class DraftLetter(BaseModel):
        subject: str
        body: str

    class DisputeGuidance(BaseModel):
        steps: List[str]
        required_documents: List[str]

    class DisputeClassification(BaseModel):
        dispute_type: str = Field(description="e.g., 'excess_deduction', 'wrong_filer_status'")
        confidence: float

    class DisputeOutput(BaseModel):
        classification: DisputeClassification
        guidance: DisputeGuidance
        draft_letter: Optional[DraftLetter]
        error: Optional[str]

    parser = JsonOutputParser(pydantic_object=DisputeOutput)

    template = """You are an Expert Tax Dispute Advisor for Pakistan.
    Based on the user's dispute description and the retrieved legal context, provide actionable guidance and a draft letter.

    Context:
    {context}

    User Dispute Description:
    {dispute_text}

    User Profile:
    {user_profile}

    Instructions:
    - Identify the likely violation of tax law.
    - Advise on immediate steps (e.g., "Contact Withholding Agent").
    - Draft a formal letter to the relevant authority (FBR or Commissioner).

    Output structured JSON:
    {format_instructions}
    """

    prompt = PromptTemplate(
        template=template,
        input_variables=["dispute_text", "user_profile", "context"],
        partial_variables={"format_instructions": parser.get_format_instructions()}
    )

    chain_primary = prompt | llm_primary | parser
    chain_fallback = prompt | llm_fallback | parser

    class DisputeChainWrapper:
        def __init__(self, primary, fallback, retriever):
            self.primary = primary
            self.fallback = fallback
            self.retriever = retriever
            
        def invoke(self, inputs):
            # Setup robust logging with absolute path and console output
            import logging
            import sys
            import os
            
            logger = logging.getLogger("backend_logger")
            logger.setLevel(logging.INFO)
            
            # Clear existing handlers
            if logger.hasHandlers():
                logger.handlers.clear()
            
            # File Handler
            log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'backend_debug.log')
            fh = logging.FileHandler(log_path)
            fh.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
            logger.addHandler(fh)
            
            # Console Handler
            ch = logging.StreamHandler(sys.stderr)
            ch.setFormatter(logging.Formatter('BACKEND_LOG: %(message)s'))
            logger.addHandler(ch)

            dispute_text = inputs.get("dispute_text", "")
            user_profile = inputs.get("user_profile", {})
            
            logger.info(f"Dispute Request Received: {dispute_text[:50]}...")

            docs = self.retriever.invoke(dispute_text)
            logger.info(f"Retrieved {len(docs)} documents.")
            
            context_str = "\n\n".join(d.page_content for d in docs)
            
            input_payload = {
                "dispute_text": dispute_text, 
                "user_profile": str(user_profile), 
                "context": context_str
            }
            
            res = {}
            try:
                print("Trying primary dispute model (gemini-2.5-flash)...")
                logger.info("Trying primary model...")
                res = self.primary.invoke(input_payload)
                logger.info(f"Primary Success. Result keys: {res.keys() if isinstance(res, dict) else 'Not Dict'}")
            except Exception as e:
                logger.error(f"Primary Failed: {e}")
                if "404" in str(e) or "NOT_FOUND" in str(e):
                    print("Primary dispute model failed (404), switching to fallback (gemini-1.5-flash)...")
                    logger.info("Switching to fallback...")
                    try:
                        res = self.fallback.invoke(input_payload)
                        logger.info(f"Fallback Success. Keys: {res.keys() if isinstance(res, dict) else 'Not Dict'}")
                    except Exception as e2:
                        logger.error(f"Fallback Failed: {e2}")
                        res = {"error": f"Both models failed. {str(e2)}"}
                else:
                    logger.error(f"Non-404 Error: {e}")
                    raise e
            
            return {
                "result": res,
                "source_documents": docs
            }

    return DisputeChainWrapper(chain_primary, chain_fallback, retriever)
