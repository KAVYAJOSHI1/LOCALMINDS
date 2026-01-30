import os
import datetime
import uuid
import chromadb
from sentence_transformers import SentenceTransformer, CrossEncoder
from llama_cpp import Llama

# Setup Paths
CHROMA_PATH = "journal_chroma"
MODEL_FILENAME = "model.gguf"

# 1. Load Resources
print("\n🔄 Initializing Resources...")

# Load LLM
if not os.path.exists(MODEL_FILENAME):
    print(f"❌ Error: {MODEL_FILENAME} not found.")
    exit(1)

print(f"⏳ Loading LLM ({MODEL_FILENAME})...")
try:
    llm = Llama(
        model_path=MODEL_FILENAME,
        n_ctx=2048,
        n_threads=4,
        verbose=False
    )
    print("✅ LLM Loaded")
except Exception as e:
    print(f"❌ Failed to load LLM: {e}")
    exit(1)

# Load Chroma & Embedder
print("⏳ Loading RAG Components...")
try:
    chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)
    collection = chroma_client.get_or_create_collection(name="journal_memory")
    embedder = SentenceTransformer('all-MiniLM-L6-v2')
    reranker = CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')
    print("✅ RAG Components Loaded")
except Exception as e:
    print(f"❌ Failed to load RAG components: {e}")
    exit(1)

# Helper Functions
def save_memory(text):
    print(f"💾 Saving: '{text}'")
    vector = embedder.encode(text).tolist()
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    full_text = f"[{timestamp}] {text}"
    collection.add(
        documents=[full_text],
        embeddings=[vector],
        ids=[str(uuid.uuid4())]
    )

def recall_memory(query):
    query_vector = embedder.encode(query).tolist()
    
    # Simple semantic search
    results = collection.query(
        query_embeddings=[query_vector],
        n_results=10
    )
    
    candidates = []
    if results['documents'] and results['documents'][0]:
        candidates = results['documents'][0]
        
    if not candidates:
        return ""

    # Re-rank
    pairs = [[query, doc] for doc in candidates]
    scores = reranker.predict(pairs)
    scored_candidates = sorted(list(zip(candidates, scores)), key=lambda x: x[1], reverse=True)
    
    # Return top 2
    final = [doc for doc, score in scored_candidates[:2] if score > 0]
    return "\n".join(final)

def generate_answer(query, context):
    system_instruction = (
        "SYSTEM INSTRUCTIONS:\n"
        "You are a helpful AI journal assistant.\n"
        "1. Use the 'RELEVANT MEMORIES' below to answer the user if applicable.\n"
        "2. If the answer is not in the memories, use your own general knowledge.\n"
        "3. Be conversational and direct.\n"
    )
    
    if context:
        system_instruction += f"\nRELEVANT MEMORIES:\n{context}\n"
    
    full_prompt = f"{system_instruction}\n\nUser Query: {query}"
    
    messages = [
        {"role": "user", "content": full_prompt}
    ]
    
    print("\n🧠 Generating Answer...")
    response = llm.create_chat_completion(
        messages=messages,
        temperature=0.7,
        max_tokens=200
    )
    return response['choices'][0]['message']['content']

# --- The Test ---
secret = f"The secret password for the cloud fortress is 'Omega-77-Blue'."
print(f"\n🧪 TEST START: Injecting unique knowledge...")

# 1. Save unique fact
save_memory(secret)

# 2. Ask question
query = "What is the secret password for the cloud fortress?"
print(f"\n❓ Asking: '{query}'")

# 3. Retrieve context
context = recall_memory(query)
print(f"\n📄 Retrieved Context:\n{context}")

if "Omega-77-Blue" not in context:
    print("❌ FAIL: Did not retrieve the correct memory context.")
else:
    print("✅ Context Retrieval Successful")

# 4. Generate Answer
answer = generate_answer(query, context)
print(f"\n🤖 AI Answer:\n{answer}")

if "Omega-77-Blue" in answer:
    print("\n🎉 SUCCESS: The AI correctly answered using the RAG context!")
else:
    print("\n⚠️ WARNING: AI answer did not contain the secret. It might have ignored the context.")
