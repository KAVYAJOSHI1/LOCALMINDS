import requests
import json
import time

BASE_URL = "http://127.0.0.1:5000"

def test_proactive_greeting():
    print("🚀 TESTING PROACTIVE GREETING...\n")

    # 1. Create Past Session & Plant Event
    print("[Step 1] Creating 'Past Session' with Event...")
    resp = requests.post(f"{BASE_URL}/api/sessions", json={"title": "Past Session"})
    session_id = resp.json()['id']
    
    # User mentions event
    requests.post(f"{BASE_URL}/api/chat", json={
        "message": "I have a huge Hackathon tomorrow and I am super nervous!",
        "session_id": session_id
    })
    print("   User said: 'I have a huge Hackathon tomorrow...'")

    # 2. Simulate Frontend Logic (Fetch History)
    print("\n[Step 2] Fetching History (Simulating Script.js)...")
    hist_resp = requests.get(f"{BASE_URL}/api/sessions/{session_id}/messages")
    messages = hist_resp.json()
    
    # Construct History Block (Last 5 messages)
    recent_messages = messages[-5:]
    history_block = "\n".join([f"{m['role']}: {m['content']}" for m in recent_messages])
    
    # 3. Send Hidden System Injection
    print("\n[Step 3] Sending Hidden Analysis Prompt...")
    hidden_prompt = f"""SYSTEM_INJECTION: Analyze the following conversation history from the user's previous session.
HISTORY:
{history_block}

INSTRUCTION:  
If the user mentioned an UPCOMING event (like a hackathon, exam, meeting, date, etc.), assume it is happening TODAY.
Generate a short, warm, supportive, and CASUAL greeting to start the new session. 
Explicitly mention the event and wish them luck.
If NO event was mentioned, output exactly "NO_EVENT".
"""

    # Print the prompt for debug (optional)
    # print(f"--- Prompt Sent ---\n{hidden_prompt}\n-------------------")

    resp = requests.post(f"{BASE_URL}/api/chat", json={
        "message": hidden_prompt,
        "session_id": None # Stateless check
    })
    
    result = resp.json().get('response', 'ERROR')
    print(f"\n[Step 4] AI Result:\n'{result}'\n")

    if "Hackathon" in result or "hackathon" in result:
        print("✅ SUCCESS: Auto-Greeting logic worked! It mentioned the Hackathon.")
    elif "NO_EVENT" in result:
        print("❌ FAIL: AI replied NO_EVENT (Did not detect the hackathon).")
    else:
        print("⚠️ NOTE: AI replied, but maybe didn't mention the specific event. Check output.")

if __name__ == "__main__":
    test_proactive_greeting()
