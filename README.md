# LocalMinds 🧠
**Your Personal, Privacy-First AI Companion**

LocalMinds is a powerful, offline-capable AI journaling assistant capable of running entirely on your device or connecting to a local Python brain for advanced memory features. It combines a beautiful Flutter mobile app with a robust Python RAG (Retrieval-Augmented Generation) backend.

## 🚀 Key Features

*   **100% Offline Mode**: Run GGUF/Bin models directly on your Android device using MediaPipe GenAI (CPU).
*   **Proactive "Best Friend" AI**: The AI remembers your past conversations, deadlines, and mood. It doesn't just reply; it initiates conversations based on your history (e.g., wishing you luck for an exam mentioned yesterday).
*   **Advanced Memory (RAG)**:
    *   **Vector Database (ChromaDB)**: Stores long-term memories significantly better than standard context windows.
    *   **Re-Ranking**: Uses Cross-Encoders to filter memory for high relevance.
    *   **Sticky Profile**: Automatically learns and remembers your name and key facts.
*   **Hybrid Architecture**:
    *   **Mobile (Flutter)**: Sleek, dark-mode UI with offline inference.
    *   **Server (Python/Flask)**: Powerful backend for PC hosting, handling heavy RAG operations and larger models (Llama 3, Gemma, Mistral).
*   **Web Interface**: Access your journal and chat from any browser on your local network.

## 🛠️ Tech Stack

*   **Frontend**: Flutter (Dart), Google Fonts (Outfit), Lottie Animations.
*   **Backend**: Python, Flask, SQLite.
*   **AI/ML**:
    *   `llama-cpp-python` for GGUF model inference.
    *   `mediapipe-genai` for on-device mobile inference.
    *   `chromadb` for vector memory.
    *   `sentence-transformers` for embeddings.

## 📥 Installation

### 1. Python Server (The "Brain")
Recommended for the best experience with memory and RAG.
```bash
# Clone the repo
git clone https://github.com/KAVYAJOSHI1/LOCALMINDS.git
cd LOCALMINDS

# Create Virtual Env & Install dependencies
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Download a Model
# Place any .gguf model (e.g., Llama-3-8B-Instruct.gguf) in the root folder and rename it to 'model.gguf'

# Run Server
./start_server.sh
```
*Access the web UI at `http://localhost:5000`*

### 2. Flutter Mobile App
```bash
cd flutter_app
flutter pub get
flutter run
```
*To build APK: `flutter build apk --release`*

## 📱 Usage
1.  **Offline Mode**: Transfer a MediaPipe-compatible `.bin` model to your phone. Open the app, select the file, and chat instantly without internet.
2.  **Server Mode**: Ensure your phone and PC are on the same Wi-Fi. In the app settings, toggle "PC Server Mode" and enter your PC's IP address (displayed when starting the server).

## 🤝 Contributing
Pull requests are welcome! For major changes, please open an issue first to discuss what you would like to change.

---
*Built with ❤️ by Kavya Joshi*
