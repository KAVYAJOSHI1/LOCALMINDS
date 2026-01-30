import requests
import json
import time

BASE_URL = "http://localhost:5000/api"

def test_polish():
    print("✨ Starting Polish Verification...")
    
    # 1. Start New Session
    resp = requests.post(f"{BASE_URL}/sessions")
    session_id = resp.json()['id']
    print(f"Created Session: {session_id}")
    
    # 2. Send Message (Should trigger Auto-Title)
    msg = "I'm feeling really anxious about my date tonight. I don't know what to wear."
    print(f"User: {msg}")
    
    resp = requests.post(f"{BASE_URL}/chat", json={"message": msg, "session_id": session_id})
    ai_response = resp.json().get('response', '')
    
    print(f"🤖 AI Response:\n{ai_response}")
    
    # 3. Check Personality
    assert "assist you" not in ai_response.lower(), "❌ Failed: AI used robotic language"
    print("✅ Personality Check Passed (No robotic phrases)")
    
    # 4. Check Auto-Title
    # Wait a moment for async DB update (though server is sync, let's be safe)
    time.sleep(1) 
    resp = requests.get(f"{BASE_URL}/sessions")
    sessions = resp.json()
    
    my_session = next((s for s in sessions if s['id'] == session_id), None)
    title = my_session['title']
    print(f"🏷️ Generated Title: {title}")
    
    if title != "New Chat" and len(title.split()) <= 6:
        print("✅ Auto-Titling Passed!")
    else:
        print(f"❌ Auto-Titling Failed. Title is: '{title}'")

if __name__ == "__main__":
    test_polish()
