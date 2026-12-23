# 👵 Margaret AI – Aged-Care Communication Training Prototype

An interactive voice-enabled training prototype built for aged-care students to practice empathetic, consent-based communication with **Margaret**, a fictional 82-year-old resident experiencing mild memory loss and hesitation around showering.

## Live App
- [https://margaret-voice-ai.streamlit.app/](https://margaret-voice-ai.streamlit.app/)

## Situation, Purpose & Problem Solved
Aged-care trainees often struggle to build confidence with sensitive routines—like encouraging a resident who feels cold, tired, and worried about losing independence to take a shower—before entering live care settings. Standard text bots cannot judge vocal tone, and live roleplays are hard to schedule repeatedly. **Margaret AI** solves this by offering an on-demand voice simulator that reads spoken tone, adapts trust and mood, remembers promises across turns, pauses with an alert chime if a student appears distressed, and generates post-session feedback on communication, consent, and dignity.

## What It Does
- **Voice In & Tone Detection:** Captures student speech via `st.audio_input` and uses Gemini multimodal audio analysis to transcribe words while detecting vocal tone (e.g., *Warm & Patient*, *Rushed & Firm*, *Distressed & Panicked*).
- **Female Voice Out:** Speaks Margaret's replies at a calm pace using browser speech synthesis (`en-AU` female voice preference with English fallbacks).
- **Memory & Trust Tracking:** Maintains a live **What Margaret Remembers** sidebar and a dynamic **Trust & Comfort Level** progress bar across turns.
- **Adaptive Behavior & Difficulty Modes:** Supports *Mild Hesitation*, *Moderate Memory Loss*, and *High Anxiety / Sundowning* scenarios—softening with patience and consent or pushing back when rushed.
- **Safety Escalation Protocol:** Detects student distress, plays a two-tone Web Audio alert chime, pauses roleplay, and directs the student to speak with their trainer out of character.
- **Post-Session Coaching & Export:** Generates structured feedback on **Communication**, **Consent**, and **Dignity**, includes a **Try Saying This Instead** rewrite, and exports a downloadable `.md` trainer report.

## Setup
1. Add `GEMINI_API_KEY` in Streamlit Community Cloud **Secrets** (or local `.streamlit/secrets.toml`).
2. Run `streamlit run app.py`.
