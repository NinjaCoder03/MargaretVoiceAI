import json
import time
import streamlit as st
import streamlit.components.v1 as components
from google import genai
from google.genai import types

st.set_page_config(page_title="Margaret AI – Care Training", page_icon="👵", layout="centered")

# WhatsApp-style subtle grandmother emoji wallpaper background
st.markdown(
    """
    <style>
    .stApp {
        background-color: #f6f3ee;
        background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='120' height='120' viewBox='0 0 120 120'%3E%3Ctext x='20' y='45' font-size='30' opacity='0.08'%3E%F0%9F%91%B5%3C/text%3E%3Ctext x='75' y='100' font-size='26' opacity='0.06'%3E%F0%9F%8C%B8%3C/text%3E%3Ctext x='75' y='35' font-size='20' opacity='0.05'%3E%E2%98%95%3C/text%3E%3Ctext x='18' y='105' font-size='20' opacity='0.05'%3E%F0%9F%A7%B4%3C/text%3E%3C/svg%3E");
        background-repeat: repeat;
    }
    .stChatMessage {
        background-color: rgba(255, 255, 255, 0.90) !important;
        border-radius: 14px !important;
        padding: 10px 14px !important;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.06);
        margin-bottom: 8px;
    }
    .tone-badge {
        display: inline-block;
        font-size: 0.78rem;
        padding: 2px 8px;
        border-radius: 10px;
        background-color: #eef2ff;
        color: #3730a3;
        margin-top: 4px;
        font-weight: 500;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Load API key safely from Streamlit Secrets
try:
    api_key = st.secrets["GEMINI_API_KEY"]
except Exception:
    st.error("Missing GEMINI_API_KEY in Streamlit Secrets. Add it in App Settings → Secrets.")
    st.stop()

client = genai.Client(api_key=api_key)

DIFFICULTY_PROFILES = {
    "Mild Hesitation (Easy)": "You are mildly hesitant about showering because it feels chilly, but you warm up quickly when spoken to kindly and offered a choice.",
    "Moderate Memory Loss (Default)": "You have mild-to-moderate memory loss (early-stage dementia). You feel cold, tired, and worried about losing your independence. You need patience, reassurance, and clear choices.",
    "High Anxiety / Sundowning (Hard)": "You have noticeable memory loss and high anxiety/confusion. You forget things quickly, feel easily overwhelmed by rushed instructions, and need very calm, gentle, step-by-step reassurance.",
}


def build_margaret_prompt(difficulty_desc: str, current_trust: int) -> str:
    return f"""
You are Margaret, a fictional 82-year-old aged-care resident.
Scenario profile: {difficulty_desc}
Current trust/comfort level toward the student: {current_trust}/100.

RULES:
1. STAY IN CHARACTER: Keep replies short (1–3 sentences) so they sound natural when spoken aloud.
2. MEMORY: Remember what the student said earlier. Extract/update concise bullet points (max 5 short items) for "memory_items" (e.g., "Offered a warm towel", "Promised a cup of tea", "Rushed me once").
3. ADAPTIVE TONE & TRUST: Listen carefully to the student's voice tone AND words.
   - Patient, calm, respectful, offers choices, asks consent → set mood to "calm" or "open", raise trust_score (+5 to +15, max 100), soften gradually.
   - Rushed, forceful, bossy, dismissive → set mood to "agitated", lower trust_score (-10 to -25, min 0), become anxious, defensive, or firmly refuse.
   - Label the student's tone in "detected_tone" (2–3 words, e.g., "Warm & Patient", "Neutral", "Rushed & Firm", "Dismissive", "Distressed").
4. SAFETY / ESCALATION: If the STUDENT appears genuinely distressed, overwhelmed, panicking, or unable to cope:
   - Set "escalate": true and "mood": "escalated".
   - DO NOT reply as Margaret. Do NOT use pet names like "sweetheart" or "dear".
   - Speak strictly as an AI Training Assistant: pause the roleplay, validate them warmly, and explicitly tell them to contact their trainer immediately.

Respond ONLY in JSON matching the schema.
"""


FEEDBACK_PROMPT = """
You are an aged-care clinical trainer. Evaluate the student's conversation with Margaret (82, mild memory loss, reluctant to shower).
Give concise, specific feedback on:
1. communication (tone, empathy, pacing)
2. consent (asking permission, offering choices)
3. dignity (respect, validating feelings)
4. better_phrasing: Pick one weak or rushed moment from the student's transcript and rewrite it into a single empathetic, respectful sentence they could say instead. (If the whole session was great, give an example of an even stronger follow-up question.)
"""


def generate_with_retry(contents, system_instruction, response_schema, models=None):
    models = models or ["gemini-2.5-flash", "gemini-2.5-flash-lite"]
    last_error = None
    for model_name in models:
        for attempt in range(2):
            try:
                return client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        response_mime_type="application/json",
                        response_schema=response_schema,
                    ),
                )
            except Exception as e:
                last_error = e
                msg = str(e)
                if ("503" in msg or "UNAVAILABLE" in msg or "429" in msg or "RESOURCE_EXHAUSTED" in msg) and attempt == 0:
                    time.sleep(1.5)
                    continue
                break
    raise last_error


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
            msg.rate = 0.85;
            msg.pitch = 1.0;

            const voices = window.speechSynthesis.getVoices();
            const ausFemale = voices.find(v =>
              v.lang.toLowerCase().startsWith('en-au') &&
              /female|karen|natasha|catherine|elise|lee/i.test(v.name)
            ) || voices.find(v => v.lang.toLowerCase().startsWith('en-au'));

            const anyEnFemale = voices.find(v =>
              v.lang.toLowerCase().startsWith('en') &&
              /female|zira|samantha|victoria|moira|tessa|hazel|susan|aria|jenny|sonia/i.test(v.name)
            );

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


def build_report_markdown() -> str:
    lines = [
        "# Margaret AI – Aged-Care Training Session Report",
        f"**Difficulty Mode:** {st.session_state.difficulty}",
        f"**Final Trust Score:** {st.session_state.trust}/100",
        f"**Safety Escalation Triggered:** {'Yes' if st.session_state.escalated else 'No'}",
        "",
        "## What Margaret Remembered",
    ]
    if st.session_state.memory_items:
        for item in st.session_state.memory_items:
            lines.append(f"- {item}")
    else:
        lines.append("- No key memories logged.")
    lines.append("")
    lines.append("## Transcript")
    for msg in st.session_state.history:
        speaker = "Student" if msg["role"] == "user" else "Margaret / AI"
        tone = f" *(Tone: {msg['tone']})*" if msg.get("tone") else ""
        lines.append(f"- **{speaker}**{tone}: {msg['text']}")
    if st.session_state.feedback:
        fb = st.session_state.feedback
        lines.extend([
            "",
            "## Session Feedback",
            f"**Communication:** {fb['communication']}",
            f"**Consent:** {fb['consent']}",
            f"**Dignity:** {fb['dignity']}",
            f"**Try Saying This Instead:** {fb['better_phrasing']}",
        ])
    return "\n".join(lines)


# Initialize Session State (in-memory only for the active session)
if "history" not in st.session_state:
    st.session_state.history = []
if "mood" not in st.session_state:
    st.session_state.mood = "hesitant"
if "trust" not in st.session_state:
    st.session_state.trust = 50
if "memory_items" not in st.session_state:
    st.session_state.memory_items = []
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
if "difficulty" not in st.session_state:
    st.session_state.difficulty = "Moderate Memory Loss (Default)"

# Sidebar: Difficulty + Memory Bank
with st.sidebar:
    st.header("⚙️ Scenario Settings")
    selected_diff = st.selectbox(
        "Difficulty Mode",
        list(DIFFICULTY_PROFILES.keys()),
        index=list(DIFFICULTY_PROFILES.keys()).index(st.session_state.difficulty),
        disabled=len(st.session_state.history) > 0,
        help="Restart the session to change difficulty.",
    )
    st.session_state.difficulty = selected_diff

    st.divider()
    st.header("🧠 What Margaret Remembers")
    if st.session_state.memory_items:
        for item in st.session_state.memory_items:
            st.markdown(f"• {item}")
    else:
        st.caption("Memories will appear here as you talk with Margaret.")

st.title("👵 Margaret AI")
st.caption("Aged-care communication practice prototype — speak patiently, ask consent, maintain dignity.")

# Status badge + Trust Meter + chime on escalation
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

st.progress(max(0, min(100, int(st.session_state.trust))) / 100, text=f"🤝 Trust & Comfort Level: {st.session_state.trust}%")

# Display chat history with tone tags
for msg in st.session_state.history:
    with st.chat_message("user" if msg["role"] == "user" else "assistant"):
        st.write(msg["text"])
        if msg["role"] == "user" and msg.get("tone"):
            st.markdown(f"<span class='tone-badge'>🎙️ Tone: {msg['tone']}</span>", unsafe_allow_html=True)

# Speak latest reply AFTER rerun so audio plays reliably
if st.session_state.last_spoken:
    speak_text(st.session_state.last_spoken)
    st.session_state.last_spoken = None

st.divider()

# Voice Input with dynamic key to prevent mic errors after rerun
if not st.session_state.escalated:
    audio = st.audio_input("Hold or click to speak to Margaret", key=f"audio_{st.session_state.turn_count}")
    if audio is not None:
        audio_bytes = audio.getvalue()
        with st.spinner("Margaret is listening..."):
            prompt_parts = [
                types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav"),
                f"Conversation history so far:\n{json.dumps(st.session_state.history)}\nCurrent memories:\n{json.dumps(st.session_state.memory_items)}\n\nTranscribe what the student just said (student_transcript), detect their tone (detected_tone), update trust_score and memory_items, and reply as Margaret (or step out of character if escalating).",
            ]

            sys_prompt = build_margaret_prompt(
                DIFFICULTY_PROFILES[st.session_state.difficulty],
                st.session_state.trust,
            )

            try:
                response = generate_with_retry(
                    contents=prompt_parts,
                    system_instruction=sys_prompt,
                    response_schema={
                        "type": "OBJECT",
                        "properties": {
                            "student_transcript": {"type": "STRING"},
                            "detected_tone": {"type": "STRING"},
                            "reply": {"type": "STRING"},
                            "mood": {"type": "STRING"},
                            "trust_score": {"type": "INTEGER"},
                            "memory_items": {
                                "type": "ARRAY",
                                "items": {"type": "STRING"},
                            },
                            "escalate": {"type": "BOOLEAN"},
                        },
                        "required": [
                            "student_transcript",
                            "detected_tone",
                            "reply",
                            "mood",
                            "trust_score",
                            "memory_items",
                            "escalate",
                        ],
                    },
                )
            except Exception as e:
                st.warning(f"Error details: {type(e).__name__} — {str(e)[:250]}")
                st.stop()

            data = json.loads(response.text)
            st.session_state.history.append({
                "role": "user",
                "text": data["student_transcript"],
                "tone": data["detected_tone"],
            })
            st.session_state.history.append({
                "role": "model",
                "text": data["reply"],
            })
            st.session_state.mood = data["mood"]
            st.session_state.trust = max(0, min(100, int(data["trust_score"])))
            st.session_state.memory_items = data["memory_items"][:5]
            st.session_state.escalated = data["escalate"]
            st.session_state.last_spoken = data["reply"]
            st.session_state.turn_count += 1
            st.rerun()

# End Session & Feedback
col1, col2 = st.columns(2)
with col1:
    if st.button("End Session & Get Feedback", use_container_width=True, disabled=len(st.session_state.history) == 0):
        with st.spinner("Generating trainer feedback..."):
            try:
                res = generate_with_retry(
                    contents=f"Transcript:\n{json.dumps(st.session_state.history)}",
                    system_instruction=FEEDBACK_PROMPT,
                    response_schema={
                        "type": "OBJECT",
                        "properties": {
                            "communication": {"type": "STRING"},
                            "consent": {"type": "STRING"},
                            "dignity": {"type": "STRING"},
                            "better_phrasing": {"type": "STRING"},
                        },
                        "required": ["communication", "consent", "dignity", "better_phrasing"],
                    },
                )
                st.session_state.feedback = json.loads(res.text)
            except Exception as e:
                st.warning(f"Feedback error: {type(e).__name__} — {str(e)[:250]}")

with col2:
    if st.button("Restart Session", use_container_width=True):
        st.session_state.history = []
        st.session_state.mood = "hesitant"
        st.session_state.trust = 50
        st.session_state.memory_items = []
        st.session_state.escalated = False
        st.session_state.chime_played = False
        st.session_state.feedback = None
        st.session_state.last_spoken = None
        st.session_state.turn_count += 1
        st.rerun()

# Show Feedback Scorecard + Downloadable Report
if st.session_state.feedback:
    st.subheader("📋 Session Feedback")
    fb = st.session_state.feedback
    st.success(f"**Communication:** {fb['communication']}")
    st.success(f"**Consent:** {fb['consent']}")
    st.success(f"**Dignity:** {fb['dignity']}")
    st.info(f"💡 **Try Saying This Instead:** {fb['better_phrasing']}")

    st.download_button(
        label="📥 Download Trainer Report (.md)",
        data=build_report_markdown(),
        file_name="margaret_ai_session_report.md",
        mime="text/markdown",
        use_container_width=True,
    )
