import os
from datetime import datetime
from pymongo import MongoClient, DESCENDING
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "tax_ai_db")
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "chat_logs")

def _get_collection():
    try:
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=2000)
        # Trigger connection check
        client.server_info() 
        db = client[DB_NAME]
        return db[COLLECTION_NAME]
    except Exception as e:
        print(f"MongoDB unavailable: {e}")
        return None

async def log_chat_entry(question: str, answer: str, sources: list[dict]) -> None:
    """
    Logs chat to MongoDB safely. Non-blocking/Crash-proof.
    """
    try:
        # Note: In a high-perf production async app, we'd use 'motor' or run_in_executor.
        # For this requirement using pymongo, we wrap in a try-except block.
        col = _get_collection()
        if col is not None:
            doc = {
                "question": question,
                "answer": answer,
                "sources": sources,
                "timestamp": datetime.utcnow()
            }
            col.insert_one(doc)
    except Exception as e:
        print(f"Failed to log chat: {e}")

async def get_chat_history(limit: int = 20) -> list[dict]:
    """
    Retrieves chat history. Returns empty list if DB down.
    """
    try:
        col = _get_collection()
        if col is None:
            return []
        
        cursor = col.find().sort("timestamp", DESCENDING).limit(limit)
        results = []
        for doc in cursor:
            # Convert ObjectId to str
            doc["_id"] = str(doc["_id"])
            # Ensure timestamp is serializable (ISO format)
            if isinstance(doc.get("timestamp"), datetime):
                doc["timestamp"] = doc["timestamp"].isoformat()
            results.append(doc)
        return results
    except Exception as e:
        print(f"Failed to fetch history: {e}")
        return []
