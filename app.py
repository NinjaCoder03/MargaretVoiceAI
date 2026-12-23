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
   - Patient, calm, respectful, offers choices, asks consent → set mood to "calm" or "open", soften gradually.
   - Rushed, forceful, bossy, dismissive → set mood to "agitated", become anxious, defensive, or firmly refuse.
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

def play_alert_chime():
    """Plays a gentle two-tone 'ti-din' notification chime using Web Audio API."""
    components.html(
        """
        <script>
          (function() {
            const AudioCtx = window.AudioContext || window.webkitAudioContext;
            if (!AudioCtx) return;
            const ctx = new AudioCtx();

            function playTone(freq, startTime, duration, volume) {
              const osc = ctx.createOscillator();
              const gain = ctx.createGain();
              osc.type = 'sine';
              osc.frequency.setValueAtTime(freq, startTime);
              gain.gain.setValueAtTime(0.001, startTime);
              gain.gain.exponentialRampToValueAtTime(volume, startTime + 0.02);
              gain.gain.exponentialRampToValueAtTime(0.001, startTime + duration);
              osc.connect(gain);
              gain.connect(ctx.destination);
              osc.start(startTime);
              osc.stop(startTime + duration);
            }

            const now = ctx.currentTime;
            // Two-tone "ti-din" chime (A5 -> D6)
            playTone(880, now, 0.18, 0.25);
            playTone(1174.66, now + 0.16, 0.45, 0.25);
          })();
        </script>
        """,
        height=0,
    )

def speak_text(text: str):
    """Speaks Margaret's reply using an Australian (en-AU) female voice when available."""
    safe_text = json.dumps(text)
    components.html(
        f"""
        <script>
          function speak() {{
            window.speechSynthesis.cancel();
            const msg = new SpeechSynthesisUtterance({safe_text});
            msg.lang = 'en-AU';
            msg.rate = 0.85;   // slightly slower for an 82-year-old pace
            msg.pitch = 1.0;

            const voices = window.speechSynthesis.getVoices();
            // 1. Prefer Australian female voices
            const ausFemale = voices.find(v =>
              v.lang.toLowerCase().startsWith('en-au') &&
              /female|karen|natasha|catherine|elise|lee/i.test(v.name)
            ) || voices.find(v => v.lang.toLowerCase().startsWith('en-au'));

            // 2. Fallback to any English female voice
            const anyEnFemale = voices.find(v =>
              v.lang.toLowerCase().startsWith('en') &&
              /female|zira|samantha|victoria|moira|tessa|hazel|susan|aria|jenny|sonia/i.test(v.name)
            );

            // 3. Last fallback: any English voice
            const chosenVoice = ausFemale || anyEnFemale || voices.find(v => v.lang.toLowerCase().startsWith('en'));
            if (chosenVoice) {{
              msg.voice = chosenVoice;
            }}
            window.speechSynthesis.speak(msg);
          }}

          if (window.speechSynthesis.getVoices().length > 0) {{
            speak();
          }} else {{
            window.speechSynthesis.onvoiceschanged = speak;
          }}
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
if "chime_played" not in st.session_state:
    st.session_state.chime_played = False
if "feedback" not in st.session_state:
    st.session_state.feedback = None
if "turn_count" not in st.session_state:
    st.session_state.turn_count = 0
if "last_spoken" not in st.session_state:
    st.session_state.last_spoken = None

st.title("👵 Margaret AI")
st.caption("Aged-care communication practice prototype — speak patiently, ask consent, maintain dignity.")

# Status badge + "ti-din" chime on escalation
if st.session_state.escalated:
    st.error("🚨 **Safety Escalation Active:** Roleplay paused. Please speak with your trainer for support.")
    if not st.session_state.chime_played:
        play_alert_chime()
        st.session_state.chime_played = True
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

# Speak the latest reply AFTER rerun so audio plays reliably
if st.session_state.last_spoken:
    speak_text(st.session_state.last_spoken)
    st.session_state.last_spoken = None

st.divider()

# Voice Input with dynamic key to prevent "error occurred" after rerun
if not st.session_state.escalated:
    audio = st.audio_input("Hold or click to speak to Margaret", key=f"audio_{st.session_state.turn_count}")
    if audio is not None:
        audio_bytes = audio.getvalue()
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
            st.session_state.last_spoken = data["reply"]
            st.session_state.turn_count += 1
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
        st.session_state.chime_played = False
        st.session_state.feedback = None
        st.session_state.last_spoken = None
        st.session_state.turn_count += 1
        st.rerun()

# Show Feedback Scorecard
if st.session_state.feedback:
    st.subheader("📋 Session Feedback")
    fb = st.session_state.feedback
    st.success(f"**Communication:** {fb['communication']}")
    st.success(f"**Consent:** {fb['consent']}")
    st.success(f"**Dignity:** {fb['dignity']}")
