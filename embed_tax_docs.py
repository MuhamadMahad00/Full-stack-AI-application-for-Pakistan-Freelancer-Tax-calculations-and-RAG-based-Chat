import os
import time
from dotenv import load_dotenv
import pypdf
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_chroma import Chroma

load_dotenv()

TAX_DOCS_DIR = "./tax_docs"
VECTOR_DB_DIR = "./tax_vector_db"
COLLECTION_NAME = "tax_docs"

def main():
    print("Embedding Process starting with text-embedding-004...")
    
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key: return

    all_docs = []
    # Try all PDFs again now that we have a working model
    for f in os.listdir(TAX_DOCS_DIR):
        if f.endswith(".pdf"):
            print(f"Reading {f}...")
            try:
                reader = pypdf.PdfReader(os.path.join(TAX_DOCS_DIR, f))
                for i, page in enumerate(reader.pages):
                    text = page.extract_text()
                    if text and text.strip():
                        all_docs.append(Document(page_content=text, metadata={"source": f, "page": i+1}))
            except: pass

    if not all_docs: return

    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)
    splits = splitter.split_documents(all_docs)
    print(f"Generated {len(splits)} chunks.")

    embeddings = GoogleGenerativeAIEmbeddings(
        model="models/text-embedding-004",
        google_api_key=api_key
    )

    if os.path.exists(VECTOR_DB_DIR):
        import shutil
        try: shutil.rmtree(VECTOR_DB_DIR)
        except: pass

    # Batching to stay safe
    batch_size = 20
    vectorstore = None
    
    for i in range(0, len(splits), batch_size):
        batch = splits[i : i + batch_size]
        print(f"Batch {i//batch_size + 1}/{(len(splits)-1)//batch_size + 1}...")
        
        for attempt in range(5):
            try:
                if vectorstore is None:
                    vectorstore = Chroma.from_documents(
                        documents=batch,
                        embedding=embeddings,
                        persist_directory=VECTOR_DB_DIR,
                        collection_name=COLLECTION_NAME
                    )
                else:
                    vectorstore.add_documents(batch)
                break
            except Exception as e:
                print(f"Retry {attempt+1}: {e}")
                time.sleep(5)
        
        time.sleep(1)

    print(f"SUCCESS: Vector DB ready.")

if __name__ == "__main__":
    main()
