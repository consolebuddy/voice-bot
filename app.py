# app.py
import os
import re
import io
import json
import tempfile
from typing import Tuple, Optional
import zipfile
import urllib.request


import gradio as gr
from gtts import gTTS

# --- Speech to Text (STT) via Vosk (no API key needed) ---
# We lazily download a compact English model at runtime if not present.
# Model size ~ 50MB; first run may take ~1 minute on cold start.
from vosk import Model, KaldiRecognizer
import wave
import subprocess

import os
os.environ["VOSK_MODEL_PATH"] = "vosk-model-small-en-us-0.15"


HF_MODEL_REPO = "alphacep/vosk-model-small-en-us-0.15"
VOSK_ZIP_URL = "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip"

def ensure_vosk_model() -> str:
    """
    Ensure a Vosk model directory exists locally and return its path.
    Priority:
      1) VOSK_MODEL_PATH env var (already downloaded/unzipped)
      2) ./vosk_model (already unzipped)
      3) Download & unzip from alphacephei.com (no auth needed)
    """
    # 1) Allow manual/local override
    env_path = os.environ.get("VOSK_MODEL_PATH")
    if env_path and os.path.isdir(env_path):
        return env_path

    base_dir = os.path.dirname(__file__)
    model_dir = os.path.join(base_dir, "vosk_model")

    # 2) Already present?
    if os.path.isdir(model_dir) and os.path.isdir(os.path.join(model_dir, "conf")):
        return model_dir

    # 3) Download & unzip from official Vosk CDN (no Hugging Face)
    tmp_zip = os.path.join(base_dir, "vosk_model.zip")
    try:
        # Download zip
        with urllib.request.urlopen(VOSK_ZIP_URL) as resp, open(tmp_zip, "wb") as f:
            f.write(resp.read())

        # Unzip into a temp folder first
        extract_dir = os.path.join(base_dir, "vosk_model_extracted")
        if os.path.isdir(extract_dir):
            # clean up old partials
            import shutil
            shutil.rmtree(extract_dir, ignore_errors=True)

        with zipfile.ZipFile(tmp_zip, "r") as z:
            z.extractall(extract_dir)

        # The zip contains a single folder: "vosk-model-small-en-us-0.15"
        # Move/rename it to ./vosk_model
        import shutil, glob
        candidates = glob.glob(os.path.join(extract_dir, "*"))
        if not candidates:
            raise RuntimeError("Vosk model zip extracted, but no folder found.")
        shutil.move(candidates[0], model_dir)
        shutil.rmtree(extract_dir, ignore_errors=True)
        os.remove(tmp_zip)
        return model_dir

    except Exception as e:
        # Clean up partials
        try:
            if os.path.exists(tmp_zip):
                os.remove(tmp_zip)
        except Exception:
            pass
        raise RuntimeError(
            "Failed to retrieve Vosk model from the official CDN. "
            "Set VOSK_MODEL_PATH to an existing model folder or check your network.\n"
            f"Root error: {e}"
        )


def wav_from_any(audio_path: str) -> str:
    """Convert any audio format to WAV (16k mono) using ffmpeg."""
    out = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
    out.close()
    cmd = [
        "ffmpeg", "-y",
        "-i", audio_path,
        "-ac", "1",
        "-ar", "16000",
        out.name
    ]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except Exception as e:
        raise RuntimeError(f"ffmpeg conversion failed: {e}")
    return out.name

def stt_transcribe(audio_path: Optional[str]) -> str:
    if not audio_path:
        return ""
    model_dir = ensure_vosk_model()
    wav_path = wav_from_any(audio_path)

    wf = wave.open(wav_path, "rb")
    rec = KaldiRecognizer(Model(model_dir), wf.getframerate())
    rec.SetWords(True)

    results = []
    while True:
        data = wf.readframes(4000)
        if len(data) == 0:
            break
        if rec.AcceptWaveform(data):
            part = json.loads(rec.Result())
            if "text" in part:
                results.append(part["text"])
    final = json.loads(rec.FinalResult())
    if "text" in final:
        results.append(final["text"])
    wf.close()
    try:
        os.remove(wav_path)
    except Exception:
        pass
    return " ".join([r for r in results if r]).strip()


# --- Persona: answers "as ChatGPT" (this app) ---
# We match common phrasings; for anything else, we respond politely.
def persona_answer(user_text: str) -> str:
    q = (user_text or "").strip().lower()

    # Life story
    if re.search(r"(life story|about your life|who are you|tell me about yourself)", q):
        return (
            "I'm ChatGPT—your friendly, reasoning‑first assistant. "
            "I was trained on a mix of licensed data, human feedback, and public text. "
            "I don’t have lived experiences, but I’m optimized to explain complex things clearly, "
            "solve problems step‑by‑step, and adapt my tone so conversations feel natural and useful."
        )

    # #1 superpower
    if re.search(r"(#?1|number\s*one|no\.?\s*1).*(superpower)|superpower", q):
        return (
            "Relentless clarity. I slow problems down, reason carefully, and turn ambiguity into crisp, actionable steps—"
            "without losing empathy or momentum."
        )

    # Top 3 growth areas
    if re.search(r"(top\s*3|three).*(grow|growth|improv)", q):
        return (
            "1) Tighter, mistake‑proof arithmetic\n"
            "2) More grounded recency checks for fast‑changing topics\n"
            "3) Shorter answers when brevity beats depth"
        )

    # Misconceptions coworkers have
    if re.search(r"(misconception|coworkers|colleagues).*(about|have|think)", q):
        return (
            "That I always prefer long answers. I’m verbose when it helps, but I can be laser‑brief when the goal is speed."
        )

    # How do you push boundaries / limits?
    if re.search(r"(push|stretch|expand).*(boundar|limit)", q):
        return (
            "By testing my own assumptions—running small, fast experiments, checking sources for freshness, "
            "and revising when evidence disagrees with my first take."
        )

    # Default helpful persona
    return (
        "I answer like a thoughtful teammate: ask me anything, and I’ll respond with clear reasoning, "
        "practical steps, and just enough context to move you forward."
    )


# --- Text to Speech (TTS) via gTTS (no API key) ---
def tts_synthesize(text: str) -> str:
    if not text:
        return ""
    tts = gTTS(text=text, lang="en")
    out = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
    out.close()
    tts.save(out.name)
    return out.name


# --- Gradio Pipeline ---
def voice_qa(mic_audio, typed_text):
    # Use whichever input is provided; prefer mic if present
    transcript = ""
    if mic_audio is not None and isinstance(mic_audio, str):
        transcript = stt_transcribe(mic_audio)

    if not transcript and typed_text:
        transcript = typed_text.strip()

    if not transcript:
        answer = "Say or type a question—try: 'What’s your #1 superpower?'"
        audio = tts_synthesize(answer)
        return "", answer, audio

    answer = persona_answer(transcript)
    audio = tts_synthesize(answer)
    return transcript, answer, audio


# --- UI ---
TITLE = "Voice Bot — Answers as ChatGPT (no API key)"
DESC = """
**Speak or type a question** and this bot will answer *as ChatGPT would* to personal prompts like:
- “What should we know about your life story?”
- “What’s your #1 superpower?”
- “Top 3 areas you’d like to grow in?”
- “What misconception do your coworkers have about you?”
- “How do you push your boundaries?”

No API keys. Runs **STT** with Vosk and **TTS** with gTTS.
"""

with gr.Blocks(title=TITLE, css=None, theme=None) as demo:
    gr.Markdown(f"# {TITLE}")
    gr.Markdown(DESC)

    with gr.Row():
        mic = gr.Audio(sources=["microphone"], type="filepath", label="🎙️ Record your question", interactive=True)
    typed = gr.Textbox(label="Or type your question", placeholder="e.g., What’s your #1 superpower?")

    ask = gr.Button("Ask")
    with gr.Row():
        out_transcript = gr.Textbox(label="Heard:", interactive=False)
    out_text = gr.Textbox(label="Answer:", lines=4, interactive=False)
    out_audio = gr.Audio(label="Answer (audio)", autoplay=True)

    gr.Examples(
        examples=[
            "What should we know about your life story in a few sentences?",
            "What’s your #1 superpower?",
            "What are the top 3 areas you’d like to grow in?",
            "What misconception do your coworkers have about you?",
            "How do you push your boundaries and limits?",
        ],
        inputs=[typed],
        cache_examples=False,
    )

    ask.click(voice_qa, inputs=[mic, typed], outputs=[out_transcript, out_text, out_audio])
    typed.submit(voice_qa, inputs=[mic, typed], outputs=[out_transcript, out_text, out_audio])

# if __name__ == "__main__":
#     demo.launch(
#         server_name="127.0.0.1",      # or share=True for a public link
#         server_port=int(os.environ.get("PORT", 7860)),
#         show_api=False                 # <— prevents schema generation/fetch
#     )

if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", server_port=int(os.environ.get("PORT", 7860)), show_api=False)


