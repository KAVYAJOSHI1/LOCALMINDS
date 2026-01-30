import requests
import json
import time

BASE_URL = "http://localhost:5000/api"

def print_step(step):
    print(f"\n--- {step} ---")

def test_web_flow():
    print("🚀 Starting Web Version Verification Logic...")

    # 1. Start a Session (Day 1)
    print_step("Phase 1: Planting the Seed")
    resp = requests.post(f"{BASE_URL}/sessions")
    session_data = resp.json()
    session_id_1 = session_data['id']
    print(f"Created Session 1: {session_id_1}")

    # 2. Plant Memory
    msg = "I have a huge Hackathon presentation tomorrow morning with Kavya."
    print(f"User: {msg}")
    requests.post(f"{BASE_URL}/chat", json={"message": msg, "session_id": session_id_1})
    
    # 3. Simulate New Day / Refresh (New Session)
    print_step("Phase 2: The 'Wake Up' (Simulated Client Logic)")
    # The web app logic I wrote does this:
    # a. Fetches list of sessions.
    # b. Gets messages from the MOST RECENT session (Session 1).
    # c. Sends a hidden prompt to analyze it.
    
    # Step A: Get Sessions
    resp = requests.get(f"{BASE_URL}/sessions")
    sessions = resp.json()
    last_session_id = sessions[0]['id']
    print(f"Web Client found last session: {last_session_id}")
    
    # Step B: Get History
    resp = requests.get(f"{BASE_URL}/sessions/{last_session_id}/messages")
    messages = resp.json()
    
    # Construct History Block (Simulating script.js logic)
    recent_msgs = messages[-5:]
    history_block = "\n".join([f"{m['role']}: {m['content']}" for m in recent_msgs])
    print(f"Constructed History Context:\n{history_block}")
    
    # Step C: Send Hidden Prompt
    hidden_prompt = f"""
SYSTEM: Analyze the following conversation history from the user's previous session.
HISTORY:
{history_block}

INSTRUCTION:  
If the user mentioned an UPCOMING event (like a hackathon, exam, meeting, date, etc.), assume it is happening TODAY.
Generate a short, warm, supportive, and CASUAL greeting to start the new session. 
Explicitly mention the event and wish them luck.
If NO event was mentioned, output exactly "NO_EVENT".
"""
    print_step("Sending Proactive Check to API...")
    resp = requests.post(f"{BASE_URL}/chat", json={"message": hidden_prompt, "session_id": None})
    result = resp.json().get('response', '')
    
    print(f"🤖 AI Proactive Response:\n{result}")
    
    # Verification
    if "hackathon" in result.lower() and "kavya" in result.lower() and "NO_EVENT" not in result:
        print("\n✅ Web Logic PASSED: Event remembered and proactive greeting generated!")
    elif "hackathon" in result.lower() or "presentation" in result.lower():
         print("\n✅ Web Logic PASSED (Partial): Event remembered!")
    else:
        print("\n❌ Web Logic FAILED: key elements missing.")

if __name__ == "__main__":
    try:
        test_web_flow()
    except Exception as e:
        print(f"Test Failed: {e}")
        print("Ensure the server is running on localhost:5000")
