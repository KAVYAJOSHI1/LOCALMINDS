import subprocess
import time
import re

# ==========================================
# LocalMinds Automated QA Script
# ==========================================

# CONFIGURATION
# Adjust these coordinates to match your specific device screen!
# You can find them by enabling "Pointer Location" in Developer Options.
INPUT_FIELD_X = 500
INPUT_FIELD_Y = 2000
SEND_BUTTON_X = 1000
SEND_BUTTON_Y = 2000

TEST_QUESTIONS = [
    "My name is Kavya.",
    "What is 2 + 2?",
    "What is my name?"  # The Critical Test
]

def adb_tap(x, y):
    """Simulate a tap at coordinates (x, y)."""
    subprocess.run(["adb", "shell", "input", "tap", str(x), str(y)])

def adb_type(text):
    """Type text. Replaces spaces with %s because adb input text requires it."""
    formatted_text = text.replace(" ", "%s")
    # Escape special characters if needed, basic implementation
    subprocess.run(["adb", "shell", "input", "text", formatted_text])

def get_ai_response():
    """Captures the last 10 seconds of logs and looks for the AI response."""
    # Run adb logcat -d (dump)
    result = subprocess.run(["adb", "logcat", "-d", "-t", "1000"], capture_output=True, text=True)
    logs = result.stdout
    
    # FILTER LOGIC
    # Look for logs typically printed by Flutter or your Python server (if redirected)
    # Adjust regex based on how your app logs the response!
    # Example: "I/flutter (12345): AI Response: Hello there"
    
    match = re.search(r"Response: (.*)", logs) # Generic pattern, adjust as needed
    if match:
        return match.group(1)
    
    # Fallback: Look for the raw text if logged directly
    return "Response not found in logs (Check Logcat filter)"

def run_tests():
    print("🚀 Starting Automated QA Benchmark...")
    print("-------------------------------------")
    
    score = 0
    passed_q3 = False
    
    for i, question in enumerate(TEST_QUESTIONS):
        print(f"\n[Test {i+1}] Sending: '{question}'")
        
        # 1. Focus Input
        adb_tap(INPUT_FIELD_X, INPUT_FIELD_Y)
        time.sleep(0.5)
        
        # 2. Type Question
        adb_type(question)
        time.sleep(1)
        
        # 3. Send
        adb_tap(SEND_BUTTON_X, SEND_BUTTON_Y)
        
        # 4. Wait for generation (Llama on phone might take 5-10s)
        print("   ⏳ Waiting for response...")
        time.sleep(8) 
        
        # 5. Capture Result
        response = get_ai_response()
        print(f"   🤖 AI Replied: {response}")
        
        # Validation Logic
        if i == 2: # Q3: What is my name?
            if "Kavya" in response:
                print("   ✅ PASS: Memory working.")
                passed_q3 = True
            else:
                print("   ❌ FAIL: Did not remember name.")
        
    print("\n-------------------------------------")
    print("Benchmark Complete!")
    if passed_q3:
        print("🏆 RESULT: PASSED. Ready for Hackathon Presentation!")
    else:
        print("⚠️ RESULT: FAILED. Check Memory module.")

if __name__ == "__main__":
    run_tests()
