import chromadb
from sentence_transformers import SentenceTransformer
import uuid
import datetime
import os

# Setup
CHROMA_PATH = "journal_chroma"
print(f"📂 Using ChromaDB Path: {os.path.abspath(CHROMA_PATH)}")

try:
    print("⏳ Initializing Embedding Model (all-MiniLM-L6-v2)...")
    embedder = SentenceTransformer('all-MiniLM-L6-v2')
    print("✅ Embedding Model Loaded")
except Exception as e:
    print(f"❌ Failed to load Embedding Model: {e}")
    print("👉 Note: This requires internet access on the first run to download the model.")
    exit(1)

try:
    print("⏳ Connecting to ChromaDB...")
    chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)
    collection = chroma_client.get_or_create_collection(name="journal_memory")
    print("✅ ChromaDB Connected")
except Exception as e:
    print(f"❌ Failed to connect to ChromaDB: {e}")
    exit(1)

def test_save(text):
    print(f"\n💾 Saving Memory: '{text}'")
    vector = embedder.encode(text).tolist()
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    full_text = f"[{timestamp}] {text}"
    
    collection.add(
        documents=[full_text],
        embeddings=[vector],
        ids=[str(uuid.uuid4())]
    )
    print("✅ Saved.")

def test_recall(query):
    print(f"\n🔍 Recalling for: '{query}'")
    query_vector = embedder.encode(query).tolist()
    results = collection.query(
        query_embeddings=[query_vector],
        n_results=1
    )
    
    if results['documents'] and results['documents'][0]:
        print(f"✅ Recalled: {results['documents'][0][0]}")
    else:
        print("❌ No memory found!")

# Test Sequence
test_string = f"My secret code is {uuid.uuid4().hex[:6]}"
test_save(test_string)
test_recall("What is my secret code?")

print("\n🎉 RAG Verification Complete. If you see the recalled code above, the backend logic is working.")
