import os
import re
from flask import Flask, request, jsonify
import threading
from flask_cors import CORS
from llama_cpp import Llama

# Serve static files from the 'web' folder
app = Flask(__name__, static_folder='web', static_url_path='')
CORS(app)

@app.route('/')
def home():
    return app.send_static_file('index.html')

# We look for a GGUF file now. 
# Users can rename their downloaded file to 'model.gguf' or we search for one.
MODEL_FILENAME = "model.gguf" 
llm = None
llm_lock = threading.Lock()

def load_model():
    global llm
    
    # Auto-detect GGUF if not found perfectly named
    target_path = MODEL_FILENAME
    if not os.path.exists(target_path):
        # Look for any .gguf file
        files = [f for f in os.listdir('.') if f.endswith('.gguf')]
        if files:
            target_path = files[0]
            print(f"ℹ️ Found GGUF file: {target_path}")
        else:
            print(f"❌ ERROR: No .gguf model found! Please download one and place it here.")
            return False

    print(f"Loading Llama Model ({target_path})... This may take a moment.")
    try:
        # Initialize Llama (Gemma, Mistral, Llama 3 - all supported)
        llm = Llama(
            model_path=target_path,
            n_ctx=2048,        # Context window
            n_threads=4,       # CPU threads to use
            verbose=False      # Less logging
        )
        print("✅ Model Loaded Successfully!")
        return True
    except Exception as e:
        print(f"❌ Failed to load model: {e}")
        return False

# Initialize model on startup
if not load_model():
    print("WARNING: Model failed to load. The server is running but chat will fail.")

import sqlite3
import datetime
import uuid
import chromadb
import chromadb
from sentence_transformers import SentenceTransformer, CrossEncoder

# Database Setup
DB_NAME = "journal.db"
CHROMA_PATH = "journal_chroma"

# 1. Setup Vector DB & Embedder
print("Initializing Memory (ChromaDB + Embeddings)...")
try:
    chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)
    collection = chroma_client.get_or_create_collection(name="journal_memory")
    embedder = SentenceTransformer('all-MiniLM-L6-v2')
    # Load Cross-Encoder for Re-ranking (Smarter relevance scoring)
    print("⏳ Loading Re-ranker (Cross-Encoder)...")
    reranker = CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')
    print("✅ Memory System Ready (Advanced RAG Enabled)")
except Exception as e:
    print(f"❌ Memory Init Failed: {e}")
    chroma_client = None
    embedder = None
    reranker = None

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    # Sessions Table
    c.execute('''CREATE TABLE IF NOT EXISTS sessions
                 (id TEXT PRIMARY KEY,
                  title TEXT,
                  created_at DATETIME DEFAULT CURRENT_TIMESTAMP)''')
    
    # Messages Table (Updated with session_id)
    c.execute('''CREATE TABLE IF NOT EXISTS messages
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  session_id TEXT,
                  role TEXT,
                  content TEXT,
                  timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)''')
    
    # Attempt to add session_id if missing (migration hack)
    try:
        c.execute("ALTER TABLE messages ADD COLUMN session_id TEXT")
    except:
        pass # Column likely exists
    
    # Events Table (New for LocalMinds 2.0)    
    c.execute('''CREATE TABLE IF NOT EXISTS events
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  description TEXT,
                  event_date TEXT,
                  status TEXT DEFAULT 'pending',
                  created_at DATETIME DEFAULT CURRENT_TIMESTAMP)''')
    
    # User Profile Table (Sticky Memory)
    c.execute('''CREATE TABLE IF NOT EXISTS profile
                 (key TEXT PRIMARY KEY,
                  value TEXT)''')
        
    conn.commit()
    conn.close()

def save_event_if_found(text):
    """Simple keyword detection for events."""
    lower_text = text.lower()
    keywords = ["hackathon", "exam", "meeting", "presentation", "interview", "date"]
    time_markers = ["tomorrow", "next week", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    
    # Heuristic: Must have a noun AND a time marker to be worth saving automatedly
    found_noun = next((w for w in keywords if w in lower_text), None)
    found_time = next((w for w in time_markers if w in lower_text), None)
    
    if found_noun and found_time:
        try:
            conn = sqlite3.connect(DB_NAME)
            c = conn.cursor()
            # Calculate date (Simplified: Just save "tomorrow" text or assume next day for now)
            # In a real app, we'd parse the actual date.
            # For this demo, we save the text representation or today + 1 day
            
            target_date = (datetime.datetime.now() + datetime.timedelta(days=1)).strftime("%Y-%m-%d")
            
            c.execute("INSERT INTO events (description, event_date, status) VALUES (?, ?, ?)", 
                      (f"{found_noun} ({found_time})", target_date, 'pending'))
            conn.commit()
            conn.close()
            print(f"📅 Event Saved: {found_noun} on {target_date}")
        except Exception as e:
            print(f"⚠️ Failed to save event: {e}")

init_db()

def save_message_sqlite(session_id, role, content):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("INSERT INTO messages (session_id, role, content) VALUES (?, ?, ?)", (session_id, role, content))
    conn.commit()
    conn.close()

def save_memory_rag(text, role="User"):
    if not chroma_client or not embedder: return
    
    try:
        # Create vector
        vector = embedder.encode(text).tolist()
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        full_text = f"[{timestamp}] [{role}]: {text}"
        
        # Add to Chroma
        collection.add(
            documents=[full_text],
            embeddings=[vector],
            ids=[str(uuid.uuid4())]
        )
        print(f"🧠 Saved to Long-Term Memory: {text[:30]}...")
    except Exception as e:
        print(f"⚠️ Failed to save to RAG: {e}")

def recall_memory(query, n_results=3):
    if not chroma_client or not embedder: 
        print("⚠️ RAG Recall skipped (No DB/Embedder)")
        return ""
    
    try:
        print(f"🔍 Recalling memory for: '{query}'")
        query_vector = embedder.encode(query).tolist()
        
        # 1. Retrieve Candidate Memories (Broad Search) - Get more candidates (Top 10)
        results = collection.query(
            query_embeddings=[query_vector],
            n_results=50 # Fetch more to filter down
        )
        
        candidates = []
        if results['documents'] and results['documents'][0]:
            raw_docs = results['documents'][0]
            # Smart Filter: Remove exact matches to the query (to avoid retrieving the question itself)
            # and remove duplicates.
            seen = set()
            for doc in raw_docs:
                cleaned_doc = doc.lower().strip()
                # fast rough check: if query appears exactly in doc or doc is query
                # We want to filter out "What is my name?" if query is "What is my name?"
                # But we keep "[timestamp] What is my name?" so we need to be careful.
                # The stored format is "[timestamp] text".
                
                # Extract text part after timestamp "YYYY-MM-DD HH:MM:SS] "
                # Simplest hack: check if query is in doc (lenient). 
                # Better: Check similarity or just rely on the fact that we want ANSWERS not QUESTIONS.
                
                # Let's just use the re-ranker but take duplicates out.
                if doc not in seen:
                    candidates.append(doc)
                    seen.add(doc)

        # Filter out docs that are just the query itself (ignoring timestamp)
        filtered_candidates = []
        for doc in candidates:
            # Check if likely just the previous question
            # Doc format: "[2026-01-24 18:37:56] what is my name ??"
            content = doc.split("] ", 1)[-1] if "] " in doc else doc
            
            # Distance check or simple string match
            # If Content is almost equal to Query, SKIP
            if content.strip().lower() != query.strip().lower():
                filtered_candidates.append(doc)
        
        candidates = filtered_candidates

        
        if not candidates:
            print("ℹ️ No relevant memories found (candidates empty).")
            return ""

        # 2. Re-rank Candidates (Smart Filtering)
        if reranker:
            # Cap at 20 for performance
            candidates = candidates[:20]
            print(f"⚖️ Re-ranking {len(candidates)} candidates...")
            # Cross-Encoder expects pairs: [[Query, Doc1], [Query, Doc2], ...]
            pairs = [[query, doc] for doc in candidates]
            scores = reranker.predict(pairs)
            
            # Combine doc + score
            scored_candidates = sorted(list(zip(candidates, scores)), key=lambda x: x[1], reverse=True)
            
            # Select Top N (e.g., Top 3)
            final_memories = []
            for doc, score in scored_candidates[:n_results]:
                print(f"   ⭐ Score {score:.4f}: {doc[:50]}...")
                # Optional: Thresholding (e.g. score > 0)
                if score > -5.0: # MS MARCO scores are unnormalized logits, but >0 usually means relevant
                    final_memories.append(doc)
            
            if final_memories:
                 # Clean up output
                return "\n".join(final_memories)
            else:
                print("   ❌ All candidates filtered out by Low Relevance.")
                return ""
        else:
            # Fallback if Re-ranker failed to load
            return "\n".join(candidates[:n_results])

    except Exception as e:
        print(f"⚠️ Memory Recall Failed: {e}")
        return ""

def get_recent_history(session_id, limit=10):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    if session_id:
        c.execute("SELECT role, content FROM messages WHERE session_id = ? ORDER BY id DESC LIMIT ?", (session_id, limit))
    else:
        # Fallback for legacy messages (NULL session_id)
        c.execute("SELECT role, content FROM messages WHERE session_id IS NULL ORDER BY id DESC LIMIT ?", (limit,))
        
    rows = c.fetchall()
    conn.close()
    return rows[::-1]

@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({"status": "online", "model_loaded": llm is not None})

# --- Session Management ---

@app.route('/api/sessions', methods=['GET', 'POST'])
def handle_sessions():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    if request.method == 'POST':
        # Create new session
        session_id = str(uuid.uuid4())
        title = "New Chat" # Could utilize LLM to generate title later
        c.execute("INSERT INTO sessions (id, title) VALUES (?, ?)", (session_id, title))
        conn.commit()
        conn.close()
        return jsonify({"id": session_id, "title": title})
    
    # List sessions
    c.execute("SELECT id, title FROM sessions ORDER BY created_at DESC")
    rows = c.fetchall()
    conn.close()
    return jsonify([{"id": r[0], "title": r[1]} for r in rows])

@app.route('/api/sessions/<session_id>', methods=['DELETE'])
def delete_session(session_id):
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        c.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
        conn.commit()
        conn.close()
        return jsonify({"status": "deleted"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/sessions/<session_id>/messages', methods=['GET'])
def get_session_messages(session_id):
    """Get full message history for a specific session"""
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT role, content, timestamp FROM messages WHERE session_id = ? ORDER BY id ASC", (session_id,))
        rows = c.fetchall()
        conn.close()
        history = [{"role": r[0], "content": r[1], "timestamp": r[2]} for r in rows]
        return jsonify(history)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/history', methods=['GET', 'DELETE'])
def handle_history():
    # Legacy endpoint kept for "Clear All" functionality
    if request.method == 'DELETE':
        try:
            conn = sqlite3.connect(DB_NAME)
            c = conn.cursor()
            c.execute("DELETE FROM messages")
            c.execute("DELETE FROM sessions")
            conn.commit()
            conn.close()
            
            if chroma_client:
                chroma_client.delete_collection(name="journal_memory")
                global collection
                collection = chroma_client.get_or_create_collection(name="journal_memory")

            print("DATA CLEARED")
            return jsonify({"status": "cleared"})
        except Exception as e:
            return jsonify({"error": str(e)}), 500
            
    # GET with optional session_id query param
    session_id = request.args.get('session_id')
    
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    if session_id:
         c.execute("SELECT role, content, timestamp FROM messages WHERE session_id = ? ORDER BY id ASC", (session_id,))
    else:
         # Fallback to show everything or just nulls? 
         # Showing everything for debugging but arguably should be just NULLs
         c.execute("SELECT role, content, timestamp FROM messages WHERE session_id IS NULL ORDER BY id ASC")

    rows = c.fetchall()
    conn.close()
    
    history = [{"role": r[0], "content": r[1], "timestamp": r[2]} for r in rows]
    return jsonify(history)

@app.route('/api/events/pending', methods=['GET'])
def get_pending_events():
    """Retrieve events that happened 'yesterday' or are pending discussion."""
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        # For demo purposes, fetch ANY pending event created recently
        # In production, check: status='pending' AND date <= today
        c.execute("SELECT description, event_date FROM events WHERE status = 'pending' ORDER BY id DESC LIMIT 1")
        row = c.fetchone()
        conn.close()
        
        if row:
            return jsonify({"event": row[0], "date": row[1]})
        else:
            return jsonify({}) # No events
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/chat', methods=['POST'])
def chat():
    if not llm:
         return jsonify({"error": "Model not loaded. Please add a .gguf file and restart."}), 503

    data = request.json
    print(f"DEBUG: Received chat request: {data}")
    prompt = data.get('message', '')
    session_id = data.get('session_id') # New param
    
    if not prompt:
        return jsonify({"error": "No message provided"}), 400

    # 1. Save User Message to SQLite (Short-Term UI)
    is_system_injection = prompt.startswith("SYSTEM_INJECTION")
    
    # 0. Sticky Memory Extraction
    # Regex to catch "My name is X" or "I am X" (simple heuristic)
    try:
        name_match = re.search(r"(?:my name is|i am|call me) ([a-zA-Z]+)", prompt, re.IGNORECASE)
        if name_match:
            extracted_name = name_match.group(1)
            # Avoid capturing common words if "I am [adjective]"
            blacklist = ["feeling", "sad", "happy", "angry", "confused", "tired", "anxious", "excited", "ready", "going", "looking"]
            if extracted_name.lower() not in blacklist:
                conn = sqlite3.connect(DB_NAME)
                c_profile = conn.cursor()
                c_profile.execute('INSERT OR REPLACE INTO profile (key, value) VALUES (?, ?)', ('user_name', extracted_name))
                conn.commit()
                conn.close()
                print(f"🧠 MEMORY UPDATED: User name is {extracted_name}")
    except Exception as e:
        print(f"⚠️ Profile Update Failed: {e}")

    if not is_system_injection:
        save_message_sqlite(session_id, "user", prompt)

    try:
        # 2. RAG: Recall Long-Term Memory
        # (Skip RAG recall for system injection to keep it focused on the instruction, 
        # or keep it if we want context for the greeting? Let's keep it but maybe it's irrelevant).
        past_context = recall_memory(prompt) if not is_system_injection else ""
        
        # 3. Build Immediate Context from History (Short-Term)
        history_rows = get_recent_history(session_id, limit=20)
        
        conversation_messages = []
        for row in history_rows:
            # Gemma works best with alternating turned based chat
            conversation_messages.append({"role": row[0], "content": row[1]})
            
        # 4. Sanitize: Ensure Alternating Roles
        sanitized_msgs = []
        if conversation_messages:
            sanitized_msgs.append(conversation_messages[0])
            for i in range(1, len(conversation_messages)):
                prev = sanitized_msgs[-1]
                curr = conversation_messages[i]
                if prev['role'] == curr['role']:
                    # Merge same roles
                    prev['content'] += "\n\n" + curr['content']
                else:
                    sanitized_msgs.append(curr)
                    
        # 5. Inject RAG Context via SYSTEM PROMPT (Proactive Companion)
        # Fetch User Name from Profile
        user_name = "User"
        try:
            conn = sqlite3.connect(DB_NAME)
            c_profile = conn.cursor()
            c_profile.execute("SELECT value FROM profile WHERE key='user_name'")
            row = c_profile.fetchone()
            if row:
                user_name = row[0]
            conn.close()
        except:
            pass

        system_instruction = (
            "### SYSTEM CONFIGURATION\n"
            "- **AI Name:** LocalMinds (You are a helpful, offline AI Agent).\n"
            f"- **User Name:** {user_name} (The Human Developer).\n"
            "\n"
            "### PRIME DIRECTIVES\n"
            f"1. **IDENTITY RULE:** You are LocalMinds. You are NOT {user_name}. Never introduce yourself as {user_name}.\n"
            f"2. **CONTEXT RULE:** {user_name} is the user. Address them by name.\n"
            f"3. **TASK RULE:** If {user_name} asks for a pitch or text, generate it immediately. Do not ask follow-up questions.\n"
            "\n"
            "### CURRENT CONTEXT\n"
            f"The user ({user_name}) is preparing for a Hackathon.\n"
        )
        
        if past_context:
            system_instruction += f"\nUSER'S PAST HISTORY / CONTEXT:\n{past_context}\n"
        
        # FIX: Merge System Prompt into the FIRST User Message
        # (Some models like Gemma do not support 'system' role)
        if sanitized_msgs:
            first_msg = sanitized_msgs[0]
            if first_msg['role'] == 'user':
                first_msg['content'] = system_instruction + "\n\nUser Query: " + first_msg['content']
            else:
                # If conversation starts with assistant (rare), prepend a new user msg
                sanitized_msgs.insert(0, {"role": "user", "content": system_instruction})
        else:
             # Fallback if empty
            sanitized_msgs.append({"role": "user", "content": system_instruction})
            
        # Prioritize Key Event Injection if detected
        if is_system_injection:
             # Append the injection to the end of the context to ensure it is the last instruction seen
             if sanitized_msgs and sanitized_msgs[-1]['role'] == 'user':
                 sanitized_msgs[-1]['content'] += "\n\n" + prompt
             else:
                 sanitized_msgs.append({"role": "user", "content": prompt})


        # Fix: Add strict stop tokens to prevent "User:" hallucinations
        print("DEBUG: Starting LLM generation...")
        with llm_lock:
            response = llm.create_chat_completion(
                messages=sanitized_msgs,
                temperature=0.7,
                max_tokens=200,  # Force concise, text-message-like responses
                stop=["User:", "[User]", "User", "\nUser", "user:", "model:", "\nuser", "\nmodel", "<start_of_turn>"] 
            )
        print("DEBUG: LLM generation complete.")
        
        # 7. Save AI Response
        response_text = response['choices'][0]['message']['content']
        save_message_sqlite(session_id, "assistant", response_text)
        
        # Save AI response to RAG
        save_memory_rag(response_text, role="Assistant")
        
        # 8. Save User Input to RAG (Long-Term)
        if not is_system_injection:
            save_memory_rag(prompt, role="User")
            save_event_if_found(prompt)
            
            # --- Auto-Titling Logic ---
            # Check if this is the start of a session (or title is default)
            conn = sqlite3.connect(DB_NAME)
            c = conn.cursor()
            c.execute("SELECT title, (SELECT COUNT(*) FROM messages WHERE session_id = ?) as cnt FROM sessions WHERE id = ?", (session_id, session_id))
            row = c.fetchone()
            conn.close()
            
            if row and (row[0] == "New Chat" or row[1] <= 2):
                # Generate a title
                # We do a quick completion for title based on USER prompt only
                try:
                    # Fix: Some models don't support 'system' role. Use 'user' for instruction.
                    # Also being very strict to avoid "Sure, here is..."
                    print("DEBUG: Generating title...")
                    with llm_lock:
                        title_res = llm.create_chat_completion(
                            messages=[
                                {"role": "user", "content": f"Create a very short (3-5 words) conversational title for this message. Examples: 'Hackathon Prep', 'Meeting Notes', 'Feeling Nervous'.\n\nMessage: {prompt}\n\nTitle:"}
                            ],
                            max_tokens=20, # Increased slightly
                            temperature=0.5 # slightly more creative
                        )
                    raw_title = title_res['choices'][0]['message']['content'].strip()
                    
                    # Cleanup: Remove "Title:", quotes, bold markdown, and "Sure..."
                    clean_title = raw_title.replace("**", "").replace('"', '').replace("Title:", "").strip()
                    if "\n" in clean_title:
                        clean_title = clean_title.split("\n")[-1].strip() # Take last line if multiple
                    
                    conn = sqlite3.connect(DB_NAME)
                    c = conn.cursor()
                    c.execute("UPDATE sessions SET title = ? WHERE id = ?", (clean_title, session_id))
                    conn.commit()
                    conn.close()
                    print(f"DEBUG: Title updated to '{clean_title}'")
                except Exception as e:
                    print(f"⚠️ Auto-title failed: {e}")
                    # conn.commit()
                    # conn.close()
                    # print(f"🏷️ Auto-titled session {session_id[:8]} to: {clean_title}")
                    print("ℹ️ Auto-titling disabled for stability.")
                except Exception as e:
                    print(f"⚠️ Auto-title failed: {e}")

        return jsonify({"response": response_text})
        
    except Exception as e:
        print(f"Generation Error: {e}")
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    print("🚀 LocalMinds Server (Journal Edition) running on port 5000...")
    app.run(host='0.0.0.0', port=5000, debug=False)
