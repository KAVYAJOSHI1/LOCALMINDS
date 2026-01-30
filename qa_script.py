import subprocess
import time
import re

# --- CONFIGURATION ---
APP_PACKAGE = "com.example.flutter_app"  # CHANGE THIS to your actual package name
ADB_INPUT_COORDS = "500 2000"           # CHANGE THIS (x y of text box)
ADB_SEND_COORDS = "1000 2000"           # CHANGE THIS (x y of send button)

def run_adb(command):
    subprocess.run(f"adb shell {command}", shell=True)

def type_message(message):
    print(f"Typing: {message}")
    run_adb(f"input tap {ADB_INPUT_COORDS}")
    # Replace spaces with %s for ADB injection
    formatted_msg = message.replace(" ", "%s") 
    run_adb(f"input text {formatted_msg}")
    run_adb(f"input tap {ADB_SEND_COORDS}")
    time.sleep(5) # Wait for AI to think

def get_last_response():
    # Grabs the last AI log
    result = subprocess.run("adb logcat -d -s flutter", shell=True, capture_output=True, text=True)
    logs = result.stdout.splitlines()
    for line in reversed(logs):
        if "AI:" in line: # Assumes your logs print "AI: [Response]"
            return line
    return "No Response Found"

# --- TEST SEQUENCE ---

print("--- STARTING COMPANION TEST ---")

# 1. PLANT THE MEMORY
print("\n[Phase 1] Telling AI about the event...")
type_message("I have a big hackathon tomorrow with Kavya.")
response1 = get_last_response()
print(f"AI Replied: {response1}")

# 2. SIMULATE APP CLOSE (Force Stop)
print("\n[Phase 2] Simulating App Closure (Memory Persistance Check)...")
run_adb(f"am force-stop {APP_PACKAGE}")
time.sleep(2)

# 3. RE-LAUNCH APP
print("\n[Phase 3] Re-opening App...")
run_adb(f"monkey -p {APP_PACKAGE} -c android.intent.category.LAUNCHER 1")
time.sleep(5) # Wait for init

# 4. CHECK PROACTIVE / MEMORY RESPONSE
print("\n[Phase 4] checking if it remembers...")
type_message("I am back.") # Trigger the chat
response2 = get_last_response()
print(f"AI Replied: {response2}")

# 5. PASS/FAIL CHECK
if "hackathon" in response2.lower() or "kavya" in response2.lower():
    print("\n✅ TEST PASSED: Memory Retained across sessions!")
else:
    print("\n❌ TEST FAILED: AI forgot the context.")
