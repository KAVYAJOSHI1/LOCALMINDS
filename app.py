import streamlit as st
# We import the specific module directly to avoid "AttributeError"
from mediapipe.tasks.python.genai import llm_inference

# --- CONFIGURATION ---
MODEL_PATH = "model.bin" 

st.set_page_config(page_title="LocalMinds AI", page_icon="🧠")
st.title("🧠 LocalMinds (Python Edition)")

@st.cache_resource
def load_model():
    print("Loading model... (This may take 10 seconds)")
    try:
        # Use the explicit import we defined at the top
        options = llm_inference.LlmInferenceOptions(
            model_path=MODEL_PATH,
            max_tokens=1024,
            temperature=0.7,
            random_seed=101
        )
        llm = llm_inference.LlmInference.create_from_options(options)
        print("Model Loaded Successfully!")
        return llm
    except Exception as e:
        st.error(f"Error loading model: {e}")
        return None

# Initialize Chat History
if "messages" not in st.session_state:
    st.session_state.messages = []

# Load the AI
llm = load_model()

# Display Chat History
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Handle User Input
if prompt := st.chat_input("Ask me anything..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    if llm:
        with st.chat_message("assistant"):
            message_placeholder = st.empty()
            message_placeholder.markdown("Thinking...")
            try:
                response_text = llm.generate_response(prompt)
                message_placeholder.markdown(response_text)
                st.session_state.messages.append({"role": "assistant", "content": response_text})
            except Exception as e:
                message_placeholder.markdown(f"Error: {e}")