import chromadb
from sentence_transformers import SentenceTransformer, CrossEncoder
import uuid
import datetime
import os

# Setup
CHROMA_PATH = "journal_chroma"

print("\n🧪 STARTING PRECISION TEST...")
print("Goal: Determine if the RAG can distinguish between very similar headers/facts.")

try:
    embedder = SentenceTransformer('all-MiniLM-L6-v2')
    reranker = CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')
    chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)
    collection = chroma_client.get_or_create_collection(name="journal_memory")
except Exception as e:
    print(f"❌ Init failed: {e}")
    exit(1)

def save_memory(text):
    vector = embedder.encode(text).tolist()
    full_text = f"[{datetime.datetime.now()}] {text}"
    collection.add(documents=[full_text], embeddings=[vector], ids=[str(uuid.uuid4())])

def check_precision(query, expected_substring):
    print(f"\n❓ Querying: '{query}'")
    query_vector = embedder.encode(query).tolist()
    
    # 1. Broad Retrieval
    results = collection.query(query_embeddings=[query_vector], n_results=10)
    candidates = results['documents'][0] if results['documents'] else []
    
    if not candidates:
        print("❌ No candidates found.")
        return

    # 2. Re-rank
    pairs = [[query, doc] for doc in candidates]
    scores = reranker.predict(pairs)
    scored_candidates = sorted(list(zip(candidates, scores)), key=lambda x: x[1], reverse=True)
    
    # Check top result
    top_doc, top_score = scored_candidates[0]
    print(f"   🏆 Top Result (Score {top_score:.4f}): \"{top_doc}\"")
    
    # Verify correctness
    if expected_substring in top_doc:
        print("   ✅ CORRECT. It picked the exact right detail.")
    else:
        print(f"   ⚠️ MISSED. Expected content containing '{expected_substring}'")
        # Show where the correct one was
        for i, (doc, score) in enumerate(scored_candidates):
            if expected_substring in doc:
                print(f"      (The correct answer was at Rank #{i+1} with score {score:.4f})")
                break

# 1. Clear previous test noise if possible (Optional, but better to just use new unique data)
# We will use unique names to avoid overlap with previous runs
unique_id = uuid.uuid4().hex[:4]
user_name = f"TestUser_{unique_id}"

print(f"\n💾 Injecting confusing facts about {user_name}...")
facts = [
    f"{user_name}'s personal email is personal@gmail.com",
    f"{user_name}'s work email is professional@corp.com",
    f"{user_name}'s old university email was student@edu.org",
    f"{user_name}'s spam email is junk@mail.com"
]

for f in facts:
    save_memory(f)
    print(f"   - {f}")

# 2. Run Tests
check_precision(f"What is {user_name}'s work email?", "professional@corp.com")
check_precision(f"What is {user_name}'s personal email?", "personal@gmail.com")
check_precision(f"email for university", "student@edu.org")

print("\n🎉 Precision Test Complete.")
