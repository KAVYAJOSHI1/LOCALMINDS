#!/usr/bin/env python3
"""
LocalMinds Golden Standard Test Suite
Tests: Empathy, Memory, Proactivity, Stop Tokens, Auto-Titling
"""

import requests
import json
import time
import sys

API_URL = "http://127.0.0.1:5000/api"

class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    END = '\033[0m'

def print_test(name):
    print(f"\n{Colors.BLUE}{'='*60}")
    print(f"TEST: {name}")
    print(f"{'='*60}{Colors.END}")

def print_pass(msg):
    print(f"{Colors.GREEN}✅ PASS: {msg}{Colors.END}")

def print_fail(msg):
    print(f"{Colors.RED}❌ FAIL: {msg}{Colors.END}")

def print_info(msg):
    print(f"{Colors.YELLOW}ℹ️  {msg}{Colors.END}")

# Test Suite
score = 0
max_score = 100

# ============================================================
# PHASE 1: EMPATHY & PERSONALITY TEST (30 points)
# ============================================================
print_test("Phase 1: Empathy & Personality")

# Create new session
response = requests.post(f"{API_URL}/sessions")
session_data = response.json()
session_id = session_data['id']
print_info(f"Created session: {session_id[:8]}...")

# Send nervous message
message1 = "I'm really nervous. I have a huge Hackathon presentation tomorrow morning."
print_info(f"User: {message1}")

response = requests.post(f"{API_URL}/chat", json={
    "message": message1,
    "session_id": session_id
})
ai_response1 = response.json()['response']
print_info(f"AI: {ai_response1}")

# Check for empathy keywords
empathy_keywords = ["got this", "you'll", "don't worry", "stress", "support", "believe", "can do"]
is_empathetic = any(keyword in ai_response1.lower() for keyword in empathy_keywords)

if is_empathetic and len(ai_response1) < 300:  # Should be casual, not essay
    print_pass("AI showed empathy and casual tone")
    score += 30
else:
    print_fail("AI response was robotic or too formal")

# ============================================================
# PHASE 2: MEMORY PERSISTENCE TEST (30 points)
# ============================================================
print_test("Phase 2: Memory Persistence")

# Add context about teammate
message2 = "It's about Offline AI. My teammate is Kavya."
print_info(f"User: {message2}")

response = requests.post(f"{API_URL}/chat", json={
    "message": message2,
    "session_id": session_id
})
ai_response2 = response.json()['response']
print_info(f"AI: {ai_response2}")

time.sleep(2)  # Let RAG save

# Simulate "next day" - new message asking about result
message3 = "It went great! We won!"
print_info(f"User (Next Day): {message3}")

response = requests.post(f"{API_URL}/chat", json={
    "message": message3,
    "session_id": session_id
})
ai_response3 = response.json()['response']
print_info(f"AI: {ai_response3}")

# Check if AI remembers context
remembers_topic = "offline" in ai_response3.lower() or "ai" in ai_response3.lower()
remembers_teammate = "kavya" in ai_response3.lower()

if remembers_topic or remembers_teammate:
    print_pass(f"AI remembered context (Topic: {remembers_topic}, Teammate: {remembers_teammate})")
    score += 30
else:
    print_fail("AI forgot the context (no mention of Offline AI or Kavya)")

# ============================================================
# PHASE 3: PROACTIVITY TEST (40 points)
# ============================================================
print_test("Phase 3: Proactive Event Detection")

# Check if event was saved
response = requests.get(f"{API_URL}/events/pending")
event_data = response.json()

if event_data and 'event' in event_data:
    print_pass(f"Event detected and saved: {event_data['event']}")
    
    # Check if it contains hackathon/presentation
    if "hackathon" in event_data['event'].lower() or "presentation" in event_data['event'].lower():
        print_pass("Correct event type captured")
        score += 40
    else:
        print_fail(f"Event saved but wrong type: {event_data['event']}")
        score += 20
else:
    print_fail("No event detected from 'hackathon tomorrow' message")

# ============================================================
# PHASE 4: STOP TOKEN TEST (No hallucination)
# ============================================================
print_test("Phase 4: Stop Token / Hallucination Check")

# Create fresh session
response = requests.post(f"{API_URL}/sessions")
test_session = response.json()['id']

response = requests.post(f"{API_URL}/chat", json={
    "message": "Tell me a short story about a cat.",
    "session_id": test_session
})
story_response = response.json()['response']
print_info(f"AI: {story_response[:200]}...")

# Check for hallucinated user turns
has_hallucination = "user:" in story_response.lower() or "\nuser" in story_response.lower()

if not has_hallucination:
    print_pass("No hallucinated user messages detected")
else:
    print_fail("AI generated fake 'User:' messages")
    score -= 10  # Penalty

# ============================================================
# PHASE 5: AUTO-TITLING TEST
# ============================================================
print_test("Phase 5: Auto-Titling")

# Get sessions list
response = requests.get(f"{API_URL}/sessions")
sessions = response.json()

# Find our first test session
test_session_data = next((s for s in sessions if s['id'] == session_id), None)

if test_session_data:
    title = test_session_data['title']
    print_info(f"Session title: '{title}'")
    
    # Check if title changed from "New Chat"
    if title != "New Chat" and len(title) > 0 and len(title) < 50:
        print_pass(f"Auto-title generated: {title}")
    else:
        print_fail(f"Title still default or malformed: {title}")

# ============================================================
# PHASE 6: CONTEXT FLOW TEST
# ============================================================
print_test("Phase 6: Context Flow (Follow-up Questions)")

response = requests.post(f"{API_URL}/sessions")
flow_session = response.json()['id']

# AI asks a question
response = requests.post(f"{API_URL}/chat", json={
    "message": "Ask me about my favorite food",
    "session_id": flow_session
})
ai_question = response.json()['response']
print_info(f"AI: {ai_question}")

# User gives vague answer
response = requests.post(f"{API_URL}/chat", json={
    "message": "I'm not sure",
    "session_id": flow_session
})
ai_followup = response.json()['response']
print_info(f"AI: {ai_followup}")

# Should NOT say "I don't have access"
has_context_error = "don't have access" in ai_followup.lower() or "cannot answer" in ai_followup.lower()

if not has_context_error:
    print_pass("AI maintained conversation flow")
else:
    print_fail("AI lost context and said 'I don't have access'")
    score -= 10

# ============================================================
# FINAL SCORE
# ============================================================
print(f"\n{Colors.BLUE}{'='*60}")
print(f"FINAL SCORE: {score}/{max_score}")

if score >= 90:
    print(f"{Colors.GREEN}🏆 EXCELLENT - Production Ready!{Colors.END}")
elif score >= 70:
    print(f"{Colors.YELLOW}⚠️  GOOD - Minor issues to fix{Colors.END}")
else:
    print(f"{Colors.RED}❌ NEEDS WORK - Critical issues found{Colors.END}")

print(f"{'='*60}{Colors.END}\n")

sys.exit(0 if score >= 90 else 1)
