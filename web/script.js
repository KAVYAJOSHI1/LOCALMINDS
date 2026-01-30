const API_URL = "http://localhost:5000/api"; // Adjust if needed
let currentSessionId = null;

const chatBox = document.getElementById('chat-box');
const userInput = document.getElementById('user-input');
const sendBtn = document.getElementById('send-btn');
const sessionsList = document.getElementById('sessions-list');
const newChatBtn = document.getElementById('new-chat-btn');
const currentChatTitle = document.getElementById('current-chat-title');

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    loadSessions();
    // Proactive Check (LocalMinds 2.1) - Trigger on refresh/load
    setTimeout(checkProactiveGreeting, 1000); // Small delay to let UI settle
});

// --- Proactive Logic ---

async function checkProactiveGreeting() {
    try {
        console.log("Checking for previous session context...");

        // 1. Get Sessions
        const sessRes = await fetch(`${API_URL}/sessions`);
        const sessions = await sessRes.json();

        if (!sessions || sessions.length === 0) return;

        // 2. Get Last Session Messages
        const lastSessionId = sessions[0].id;
        const msgRes = await fetch(`${API_URL}/sessions/${lastSessionId}/messages`);
        const messages = await msgRes.json();

        if (!messages || messages.length === 0) return;

        // 3. Construct History Block (Last 5 messages)
        const recentMessages = messages.slice(-5);
        const historyBlock = recentMessages.map(m => `${m.role}: ${m.content}`).join("\n");

        // 4. Send Analysis Prompt
        const hiddenPrompt = `SYSTEM_INJECTION: Analyze the following conversation history from the user's previous session.
HISTORY:
${historyBlock}

INSTRUCTION:  
If the user mentioned an UPCOMING event (like a hackathon, exam, meeting, date, etc.), assume it is happening TODAY.
Generate a short, warm, supportive, and CASUAL greeting to start the new session. 
Explicitly mention the event and wish them luck.
If NO event was mentioned, output exactly "NO_EVENT".
Do NOT output "NO_EVENT" if you generated a greeting.
`;

        // Send this prompt to the AI (Hidden)
        // Pass session_id: null to avoid linking to any specific session (Stateless check)
        const payload = {
            message: hiddenPrompt,
            session_id: null
        };

        const response = await fetch(`${API_URL}/chat`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        const data = await response.json();
        const result = data.response || "NO_EVENT";

        console.log("Proactive Result:", result);

        if (result.trim() !== "NO_EVENT" && result.trim().length > 0) {
            // Clean up if model appended it anyway
            const finalGreeting = result.replace("NO_EVENT", "").trim();
            // This effectively "starts" the new chat on the UI

            // Clear the default greeting if it exists
            const greetingEl = document.querySelector('.ai-greeting');
            if (greetingEl) greetingEl.remove();

            appendMessage('assistant', finalGreeting);

            // Optional: Create the actual session now so the user can reply
            // But sendMessageInternal handles creation.
        }

    } catch (e) {
        console.error("Proactive Check Failed", e);
    }
}

// --- API Calls ---

async function loadSessions() {
    try {
        const response = await fetch(`${API_URL}/sessions`);
        const sessions = await response.json();
        renderSessions(sessions);

        // Load first session or clear
        if (sessions.length > 0 && !currentSessionId) {
            loadSession(sessions[0].id, sessions[0].title);
        } else if (sessions.length === 0) {
            startNewChat(false);
        }
    } catch (e) {
        sessionsList.innerHTML = `<div class="session-item">Error loading history</div>`;
    }
}

async function loadSession(sessionId, title) {
    currentSessionId = sessionId;
    currentChatTitle.innerText = title || "Untitled Conversation";

    // Highlight active
    document.querySelectorAll('.session-item').forEach(el => el.classList.remove('active'));
    const activeEl = document.getElementById(`session-${sessionId}`);
    if (activeEl) activeEl.classList.add('active');

    // CLEAR CHAT IMMEDIATELY to prevent ghost messages/glitches
    chatBox.innerHTML = '<div class="message ai"><i class="fa-solid fa-circle-notch fa-spin"></i> Loading...</div>';

    // Fetch Messages
    try {
        const response = await fetch(`${API_URL}/sessions/${sessionId}/messages`);
        const messages = await response.json();
        renderMessages(messages);
    } catch (e) {
        console.error("Failed to load messages", e);
    }
}

async function startNewChat(callApi = true) {
    chatBox.innerHTML = `
        <div class="ai-greeting">
            <i class="fa-solid fa-robot"></i>
            <p>Hello! I'm LocalMinds, your AI companion. How can I support you today?</p>
        </div>
    `;
    currentChatTitle.innerText = "New Conversation";
    currentSessionId = null;

    // If called via button, we don't necessarily need to CREATE it on server 
    // until the first message sent, BUT for consistency with Python logic
    // let's wait until first message to create ID if null.

    document.querySelectorAll('.session-item').forEach(el => el.classList.remove('active'));
}

async function sendMessage() {
    const text = userInput.value.trim();
    if (!text) return;

    // UI Update
    appendMessage('user', text);
    userInput.value = '';

    await sendMessageInternal(text, false);
}

async function sendMessageInternal(text, isHidden) {
    // Loading State
    const loadingId = appendLoading();

    try {
        const payload = {
            message: text,
            session_id: currentSessionId
        };

        if (!currentSessionId) {
            const sessRes = await fetch(`${API_URL}/sessions`, { method: 'POST' });
            const sessData = await sessRes.json();
            currentSessionId = sessData.id;
            loadSessions();
        }

        payload.session_id = currentSessionId;

        const response = await fetch(`${API_URL}/chat`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        const data = await response.json();

        // Remove loading
        document.getElementById(loadingId).remove();

        // Append AI Response
        if (data.response) {
            appendMessage('assistant', data.response);
        } else {
            appendMessage('assistant', "Error: No response from brain.");
        }

    } catch (e) {
        if (document.getElementById(loadingId)) document.getElementById(loadingId).remove();
        console.error(e);
        if (!isHidden) appendMessage('assistant', "Connection Error. Is the server running?");
    }
}


// --- UI Helpers ---

function renderSessions(sessions) {
    sessionsList.innerHTML = '';
    sessions.forEach(session => {
        const div = document.createElement('div');
        div.className = 'session-item';
        div.id = `session-${session.id}`;

        // Title Span
        const titleSpan = document.createElement('span');
        titleSpan.innerText = session.title || "Untitled";
        titleSpan.style.flex = "1";

        // Delete Button
        const delBtn = document.createElement('button');
        delBtn.innerHTML = '<i class="fa-solid fa-trash"></i>';
        delBtn.className = 'delete-btn';
        delBtn.onclick = (e) => {
            e.stopPropagation(); // Prevent loading session
            deleteSession(session.id);
        };

        div.appendChild(titleSpan);
        div.appendChild(delBtn);

        div.onclick = () => loadSession(session.id, session.title);
        sessionsList.appendChild(div);
    });
}

async function deleteSession(sessionId) {
    if (!confirm("Delete this chat?")) return;

    try {
        await fetch(`${API_URL}/sessions/${sessionId}`, { method: 'DELETE' });

        // UI Update
        if (currentSessionId === sessionId) {
            startNewChat(false);
        }
        loadSessions(); // Refresh list
    } catch (e) {
        console.error("Delete failed", e);
    }
}

function renderMessages(messages) {
    chatBox.innerHTML = ''; // Clear chat
    messages.forEach(msg => {
        appendMessage(msg.role, msg.content);
    });
    chatBox.scrollTop = chatBox.scrollHeight;
}

function appendMessage(role, text) {
    const div = document.createElement('div');
    div.className = `message ${role === 'user' ? 'user' : 'ai'}`;

    // Simple markdown parser (very basic)
    const formattedText = text.replace(/\n/g, '<br>'); // preserve newlines
    div.innerHTML = formattedText;

    chatBox.appendChild(div);
    chatBox.scrollTop = chatBox.scrollHeight;
}

function appendLoading() {
    const id = 'loading-' + Date.now();
    const div = document.createElement('div');
    div.id = id;
    div.className = 'message ai';
    div.innerHTML = '<i class="fa-solid fa-circle-notch fa-spin"></i> Thinking...';
    chatBox.appendChild(div);
    chatBox.scrollTop = chatBox.scrollHeight;
    return id;
}

// --- Event Listeners ---

sendBtn.addEventListener('click', sendMessage);

userInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
    }
});

newChatBtn.addEventListener('click', () => startNewChat(true));
