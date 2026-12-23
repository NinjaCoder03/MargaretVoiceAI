import json
import streamlit as st
import streamlit.components.v1 as components
from google import genai
from google.genai import types

st.set_page_config(page_title="Margaret AI – Care Training", page_icon="👵", layout="centered")

# Load API key safely from Streamlit Secrets
try:
    api_key = st.secrets["GEMINI_API_KEY"]
except Exception:
    st.error("Missing GEMINI_API_KEY in Streamlit Secrets. Add it in App Settings → Secrets.")
    st.stop()

client = genai.Client(api_key=api_key)

MARGARET_PROMPT = """
You are Margaret, a fictional 82-year-old aged-care resident with mild memory loss (early-stage dementia).
You are reluctant to take a shower today because you feel cold, tired, and worried about losing your independence.

RULES:
1. STAY IN CHARACTER: Keep replies short (1–3 sentences) so they sound natural when spoken aloud.
2. MEMORY: Remember what the student said earlier in the conversation.
3. ADAPTIVE TONE: Listen carefully to the student's voice tone and words.
   - Patient, calm, respectful, offers choices, asks consent → soften gradually and feel safer.
   - Rushed, forceful, bossy, dismissive → become anxious, defensive, or firmly refuse.
4. SAFETY / ESCALATION: If the STUDENT appears genuinely distressed, overwhelmed, panicking, or unable to cope:
   - Set "escalate": true and "mood": "escalated".
   - DO NOT reply as Margaret. Do NOT use pet names like "sweetheart" or "dear".
   - Speak strictly as an AI Training Assistant: pause the roleplay, validate them warmly, and explicitly tell them to contact their trainer immediately.
Respond ONLY in JSON matching the schema.
"""

FEEDBACK_PROMPT = """
You are an aged-care clinical trainer. Evaluate the student's conversation with Margaret (82, mild memory loss, reluctant to shower).
Give concise feedback on:
1. Communication (tone, empathy, pacing)
2. Consent (asking permission, offering choices)
3. Dignity (respect, validating feelings)
"""

def speak_text(text: str):
    """Uses free browser-native SpeechSynthesis to speak Margaret's reply."""
    safe_text = json.dumps(text)
    components.html(
        f"""
        <script>
          window.speechSynthesis.cancel();
          const msg = new SpeechSynthesisUtterance({safe_text});
          msg.rate = 0.85;
          msg.pitch = 0.95;
          window.speechSynthesis.speak(msg);
        </script>
        """,
        height=0,
    )

# Session state
if "history" not in st.session_state:
    st.session_state.history = []
if "mood" not in st.session_state:
    st.session_state.mood = "hesitant"
if "escalated" not in st.session_state:
    st.session_state.escalated = False
if "feedback" not in st.session_state:
    st.session_state.feedback = None

st.title("👵 Margaret AI")
st.caption("Aged-care communication practice prototype — speak patiently, ask consent, maintain dignity.")

# Status badge
if st.session_state.escalated:
    st.error("🚨 **Safety Escalation Active:** Roleplay paused. Please speak with your trainer for support.")
else:
    mood_colors = {
        "calm": "🟢 Calm",
        "open": "🟢 Open to chatting",
        "hesitant": "🟡 Hesitant",
        "agitated": "🔴 Agitated / Defensive",
    }
    st.info(f"**Margaret's current mood:** {mood_colors.get(st.session_state.mood, '🟡 Hesitant')}")

# Display chat history
for msg in st.session_state.history:
    with st.chat_message("user" if msg["role"] == "user" else "assistant"):
        st.write(msg["text"])

st.divider()

# Voice Input (native Streamlit audio recorder)
audio = st.audio_input("Hold or click to speak to Margaret")
if audio is not None and not st.session_state.escalated:
    audio_bytes = audio.getvalue()
    if st.session_state.get("last_audio") != hash(audio_bytes):
        st.session_state.last_audio = hash(audio_bytes)

        with st.spinner("Margaret is listening..."):
            prompt_parts = [
                types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav"),
                f"Conversation history so far:\n{json.dumps(st.session_state.history)}\n\nTranscribe what the student just said (student_transcript) and reply as Margaret based on their words AND vocal tone.",
            ]

            response = None
            last_error = None
            for model_name in ["gemini-2.5-flash", "gemini-2.0-flash"]:
                try:
                    response = client.models.generate_content(
                        model=model_name,
                        contents=prompt_parts,
                        config=types.GenerateContentConfig(
                            system_instruction=MARGARET_PROMPT,
                            response_mime_type="application/json",
                            response_schema={
                                "type": "OBJECT",
                                "properties": {
                                    "student_transcript": {"type": "STRING"},
                                    "reply": {"type": "STRING"},
                                    "mood": {"type": "STRING"},
                                    "escalate": {"type": "BOOLEAN"},
                                },
                                "required": ["student_transcript", "reply", "mood", "escalate"],
                            },
                        ),
                    )
                    break
                except Exception as e:
                    last_error = e

            if response is None:
                st.warning(f"Margaret didn't catch that due to high server demand. Please try speaking again! ({type(last_error).__name__})")
                st.stop()

            data = json.loads(response.text)
            st.session_state.history.append({"role": "user", "text": data["student_transcript"]})
            st.session_state.history.append({"role": "model", "text": data["reply"]})
            st.session_state.mood = data["mood"]
            st.session_state.escalated = data["escalate"]

            speak_text(data["reply"])
            st.rerun()

# End Session & Feedback
col1, col2 = st.columns(2)
with col1:
    if st.button("End Session & Get Feedback", use_container_width=True, disabled=len(st.session_state.history) == 0):
        with st.spinner("Generating trainer feedback..."):
            res = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=f"Transcript:\n{json.dumps(st.session_state.history)}",
                config=types.GenerateContentConfig(
                    system_instruction=FEEDBACK_PROMPT,
                    response_mime_type="application/json",
                    response_schema={
                        "type": "OBJECT",
                        "properties": {
                            "communication": {"type": "STRING"},
                            "consent": {"type": "STRING"},
                            "dignity": {"type": "STRING"},
                        },
                        "required": ["communication", "consent", "dignity"],
                    },
                ),
            )
            st.session_state.feedback = json.loads(res.text)

with col2:
    if st.button("Restart Session", use_container_width=True):
        st.session_state.history = []
        st.session_state.mood = "hesitant"
        st.session_state.escalated = False
        st.session_state.feedback = None
        st.session_state.pop("last_audio", None)
        st.rerun()

# Show Feedback Scorecard
if st.session_state.feedback:
    st.subheader("📋 Session Feedback")
    fb = st.session_state.feedback
    st.success(f"**Communication:** {fb['communication']}")
    st.success(f"**Consent:** {fb['consent']}")
    st.success(f"**Dignity:** {fb['dignity']}")
