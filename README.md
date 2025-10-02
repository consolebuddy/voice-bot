# Voice Bot (No API Key) — Answers as ChatGPT

A universally accessible **voice chatbot** that answers as *ChatGPT (GPT‑5 Thinking)* would to personal questions like:
- “What should we know about your life story?”
- “What’s your #1 superpower?”
- “Top 3 areas you’d like to grow in?”
- “What misconception do your coworkers have about you?”
- “How do you push your boundaries and limits?”

✅ **No API keys** required  
✅ **Web app** with mic input & audio replies (Gradio)  
✅ **Free STT** via Vosk (small English model)  
✅ **Free TTS** via gTTS  
✅ **1‑click deploy** on Hugging Face Spaces

---

## Quick Start (Local)

```bash
# 1) Python 3.10+ recommended
pip install -r requirements.txt

# 2) Make sure ffmpeg is installed (Linux/Windows/Mac).
#    On Debian/Ubuntu: sudo apt-get update && sudo apt-get install -y ffmpeg
#    On Mac (brew): brew install ffmpeg
#    On Windows: choco install ffmpeg   (or install from ffmpeg.org)

# 3) Run the app
python app.py

# Open http://127.0.0.1:7860
```

> First run will download the small Vosk EN model (~50 MB).

---

## 1‑Click Deploy (Hugging Face Spaces)

1. Go to **https://huggingface.co/spaces** → *Create new Space*  
2. Choose **Gradio**, set *Hardware = CPU Basic*, public is fine.  
3. Upload these files:
   - `app.py`
   - `requirements.txt`
   - `README.md`
4. Click **Commit**. The app will build and launch.

That’s it! You’ll get a public URL like:  
`https://huggingface.co/spaces/<your-username>/voicebot-gpt-persona`

> The first launch may take a minute while the Vosk model downloads.

---

## How it Works

- **UI**: Gradio app with microphone input and typed text fallback
- **STT**: [Vosk small EN model](https://huggingface.co/alphacep/vosk-model-small-en-us-0.15) (no API key)
- **Routing**: Regex intents to answer the 5 target prompts in a friendly, first-person voice
- **TTS**: gTTS generates an MP3 audio reply returned to the UI

---

## Notes

- If gTTS is blocked in your region, you can switch to any local TTS engine (e.g., `pyttsx3`) with a few lines of code.
- For non-English, swap the Vosk model and gTTS language accordingly.
- This project is sized for free hosting; no GPU or paid APIs needed.
