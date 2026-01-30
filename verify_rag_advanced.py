import chromadb
from sentence_transformers import SentenceTransformer, CrossEncoder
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
    exit(1)

try:
    print("⏳ Initializing Re-ranker (cross-encoder/ms-marco-MiniLM-L-6-v2)...")
    reranker = CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')
    print("✅ Re-ranker Loaded")
except Exception as e:
    print(f"❌ Failed to load Re-ranker: {e}")
    exit(1)

try:
    print("⏳ Connecting to ChromaDB...")
    chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)
    collection = chroma_client.get_or_create_collection(name="journal_memory")
    print("✅ ChromaDB Connected")
except Exception as e:
    print(f"❌ Failed to connect to ChromaDB: {e}")
    exit(1)

def save_memory(text):
    vector = embedder.encode(text).tolist()
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    full_text = f"[{timestamp}] {text}"
    collection.add(
        documents=[full_text],
        embeddings=[vector],
        ids=[str(uuid.uuid4())]
    )

def test_retrieval_and_rerank(query):
    print(f"\n🔍 Querying: '{query}'")
    query_vector = embedder.encode(query).tolist()
    
    # 1. Retrieve candidates
    results = collection.query(
        query_embeddings=[query_vector],
        n_results=10 
    )
    
    candidates = []
    if results['documents'] and results['documents'][0]:
        candidates = results['documents'][0]
    
    print(f"found {len(candidates)} candidates.")

    if not candidates:
        print("❌ No candidates found.")
        return

    # 2. Re-rank
    print(f"⚖️ Re-ranking candidates...")
    pairs = [[query, doc] for doc in candidates]
    scores = reranker.predict(pairs)
    scored_candidates = sorted(list(zip(candidates, scores)), key=lambda x: x[1], reverse=True)
    
    print("\n🏆 Top Results after Re-ranking:")
    for doc, score in scored_candidates[:3]:
        print(f"   ⭐ Score {score:.4f}: {doc}")

# Setup Test Data
print("\n💾 seeding test data...")
test_data = [
    "I love eating apples.",
    "Apple is a technology company.",
    "The apple fell from the tree.",
    "I use an Apple iPhone.",
    "Fruit salad contains apples."
]

for text in test_data:
    save_memory(text)

# Test Queries
test_retrieval_and_rerank("Tell me about the fruit")
test_retrieval_and_rerank("Tell me about the tech company")

print("\n🎉 Advanced RAG Verification Complete.")
