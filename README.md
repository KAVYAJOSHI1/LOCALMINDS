# LocalMinds

> **Privacy-First AI. Anywhere, Anytime. No Internet Required.**

## 1. The Problem
**Privacy Risks**: Most AI tools (like ChatGPT or Gemini) send user data to the cloud. Sensitive personal or corporate data is at risk of being leaked or used for training.

**Dependency on Connectivity**: AI assistants become useless without a stable internet connection, leaving users in remote areas, flights, or high-security zones stranded.

**High Latency & Cost**: Cloud-based AI incurs server costs (API fees) and suffers from network latency.

## 2. The Solution
**LocalMinds** is a decentralized, offline generative AI assistant that runs entirely on the user's device ("Edge AI"). By leveraging lightweight Large Language Models (LLMs) and optimized on-device inference engines, LocalMinds brings the power of a chatbot to your pocket without a single byte of data leaving your phone.

## 3. Key Features
*   **100% Offline**: Works in airplane mode. Zero internet dependency.
*   **Privacy-Guaranteed**: Data is processed locally on the CPU/GPU. No servers, no logs, no leaks.
*   **Zero Latency**: Responses are generated instantly on the device, eliminating network lag.
*   **Cost-Efficient**: No recurring cloud API costs; uses the user's hardware.

## 4. The Tech Stack
We are using a Hybrid Edge-AI Stack designed for performance on commodity hardware (laptops & mobile phones).

### 🧠 The AI Engine (The Brain)
*   **Model**: Gemma 2B / Llama 3 (Quantized)
*   **Type**: Large Language Model (LLM) compressed to ~1.3 GB (Int8 Quantization).
*   **Role**: Understands natural language and generates responses.
*   **Inference Framework**: MediaPipe GenAI (by Google)
    *   **Role**: The bridge between the raw model file and our app. It handles the math (matrix multiplication) efficiently on mobile CPUs and GPUs.
    *   **Key Capabilities**: CPU/GPU acceleration, memory management.

### 💻 The Frontend (The Interface)

#### A. Mobile App (Production Vision)
*   **Framework**: Flutter (Dart)
*   **Why Flutter?**: Allows us to build a native Android/iOS app with a single codebase.
*   **Integration**: Uses the `mediapipe_genai` Dart package to talk directly to the Android NDK (Native Development Kit).
*   **State Management**: setState (Simple) / Riverpod (Scalable).

#### B. Rapid Prototype (Current Working Version)
*   **Framework**: Streamlit (Python)
*   **Why Streamlit?**: Allows for rapid testing of the model on a laptop before deploying to mobile.
*   **Language**: Python 3.12.
*   **Environment**: Virtual Environment (venv) for dependency isolation.

### 🛠 Tools & DevOps
*   **Version Control**: Git & GitHub.
*   **Android Tools**: ADB (Android Debug Bridge) for pushing large model files (~1.3GB) directly to device storage, bypassing asset limits.
*   **Build System**: Gradle (Android) / Pip (Python).

## 5. System Architecture
```mermaid
graph TD
    User[User] -->|Types Query| App[App Interface (Flutter/Streamlit)]
    App -->|Sends Text| Engine[MediaPipe Inference Engine]
    
    subgraph Device [Local Device (Phone/Laptop)]
        Engine -->|Reads Weights| Model[Model.bin (1.3 GB)]
        Model -->|Generates Tokens| Engine
    end
    
    Engine -->|Streams Response| App
    App -->|Displays Text| User
    
    Cloud[The Internet]
    Device -- X NO CONNECTION X --> Cloud
```

## 6. Future Roadmap
*   **Multimodal capabilities**: Add support for Image-to-Text (Vision) locally.
*   **RAG (Retrieval-Augmented Generation)**: Allow the AI to read your local PDF/Doc files and answer questions about them securely.
*   **Voice Mode**: Add offline Speech-to-Text (Whisper) for voice conversations.

## Setup & Installation

### Python Prototype
1.  Ensure you have Python 3.12 installed.
2.  Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```
3.  Run the app:
    ```bash
    streamlit run app.py
    ```

### Android App (Flutter)
1.  Ensure Flutter SDK is installed.
2.  Navigate to the `flutter_app` directory.
3.  Install packages:
    ```bash
    flutter pub get
    ```
4.  **Important**: Push the `model.bin` to your device.
    ```bash
    adb push model.bin /data/local/tmp/llm/model.bin
    ```
    *Note: The app is configured to look for the model in `/data/local/tmp/llm/model.bin` for this basic version.*
5.  Run on device:
    ```bash
    flutter run
    ```
