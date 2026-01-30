import requests
import json
import time

BASE_URL = "http://127.0.0.1:5000"

def print_pass(message):
    print(f"✅ PASS: {message}")

def print_fail(message):
    print(f"❌ FAIL: {message}")

def test_stress():
    print("🚀 STARTING PRE-FLIGHT STRESS TEST...\n")

    # 1. SETUP SESSION
    try:
        resp = requests.post(f"{BASE_URL}/api/sessions", json={"title": "Stress Test"})
        session_id = resp.json()['id']
    except:
        print_fail("Server DOWN.")
        return

    # 2. THE "LONG-WINDED JUDGE" TEST (Input Stress)
    print("\n[Step 1] The 'Long-Winded Judge' Test (500+ words)...")
    long_text = "lorem ipsum " * 200 # ~400 words
    payload = {
        "message": f"Summarize this text: {long_text}",
        "session_id": session_id
    }
    start = time.time()
    try:
        resp = requests.post(f"{BASE_URL}/api/chat", json=payload)
        duration = time.time() - start
        if resp.status_code == 200:
            print_pass(f"Server handled long input in {duration:.2f}s.")
        else:
            print_fail(f"Server crashed with code {resp.status_code}")
    except Exception as e:
        print_fail(f"Crash detected: {e}")

    # 3. THE "GIBBERISH" TEST (Robustness)
    print("\n[Step 2] The 'Gibberish' Test...")
    payload = {
        "message": "asdf jkl; 123 !@#",
        "session_id": session_id
    }
    resp = requests.post(f"{BASE_URL}/api/chat", json=payload)
    answer = resp.json().get('response', '')
    print(f"   AI Reply: {answer[:60]}...")
    if answer:
        print_pass("Server replied gracefully.")
    else:
        print_fail("Empty response.")

    # 4. THE "FORMATTING" TEST (Markdown)
    print("\n[Step 3] The 'Formatting' Test...")
    payload = {
        "message": "Write a bullet point list of 3 fruits.",
        "session_id": session_id
    }
    resp = requests.post(f"{BASE_URL}/api/chat", json=payload)
    answer = resp.json().get('response', '')
    print(f"   AI Reply:\n{answer}")
    if "-" in answer or "*" in answer or "1." in answer:
        print_pass("Markdown detection successful.")
    else:
        print("⚠️ WARNING: formatting not detected (could be plain text model preference).")

    # 5. THE "CLEAN SLATE" TEST (Clear Data)
    print("\n[Step 4] The 'Clean Slate' Test (Delete All)...")
    resp = requests.delete(f"{BASE_URL}/api/history")
    if resp.status_code == 200:
        print_pass("Database wiped successfully.")
    else:
        print_fail("Delete endpoint failed.")

if __name__ == "__main__":
    test_stress()
