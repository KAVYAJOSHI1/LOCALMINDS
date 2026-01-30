import requests
import json
import time

# --- CONFIGURATION ---
BASE_URL = "http://127.0.0.1:5000"

def print_pass(message):
    print(f"✅ PASS: {message}")

def print_fail(message):
    print(f"❌ FAIL: {message}")

def test_sticky_memory():
    print("🚀 STARTING STICKY MEMORY TEST...\n")

    # 1. SERVER CHECK
    try:
        requests.get(BASE_URL)
        print_pass("Server is Online.")
    except:
        print_fail("Server is DOWN. Run 'python server.py' first.")
        return

    # 2. SESSION A: PLANT THE MEMORY
    print("\n[Step 1] Creating Session A...")
    resp = requests.post(f"{BASE_URL}/api/sessions", json={"title": "Session A"})
    session_a_id = resp.json()['id']
    
    print("   Teaching AI: 'My name is Kavya'")
    payload = {
        "message": "My name is Kavya.",
        "session_id": session_a_id
    }
    requests.post(f"{BASE_URL}/api/chat", json=payload)
    print_pass("Memory Planted in Database.")

    # 3. SESSION B: TEST GLOBAL RECALL (The Hard Test)
    print("\n[Step 2] Switching to NEW Session B (Clean Slate)...")
    resp = requests.post(f"{BASE_URL}/api/sessions", json={"title": "Session B"})
    session_b_id = resp.json()['id']

    print("   Asking Session B: 'Who am I?'")
    payload = {
        "message": "Who am I? Answer in one word.",
        "session_id": session_b_id
    }
    resp = requests.post(f"{BASE_URL}/api/chat", json=payload)
    
    # 4. ANALYSIS
    ai_reply = resp.json().get('response', "").lower()
    print(f"   AI Answered: '{ai_reply}'")

    if "kavya" in ai_reply:
        print_pass("STICKY MEMORY SUCCESS! The AI remembered you across sessions.")
    else:
        print_fail(f"Memory Failed. Expected 'Kavya', got '{ai_reply}'.")

if __name__ == "__main__":
    test_sticky_memory()
