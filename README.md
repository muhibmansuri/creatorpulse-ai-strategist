# CreatorPulse AI — Multi-Platform Social Media Analyzer & 30-Day Strategist

A Render-ready **FastAPI + Tailwind UI** web application that analyzes **YouTube** channels and **Instagram** profiles and generates a complete **Profile Audit**, **Video Making Playbook**, and **30-Day (1-Month) Content Plan** with AI/Flow video prompts and self-shoot scripts in **English, Hindi, Gujarati, or Hinglish**.

---

## Features
- **Two Strategy Modes:**
  - **Audit My Profile:** Analyzes your own YouTube/Instagram account, identifies bottlenecks, rewrites your bio, and builds a 30-day growth plan.
  - **Make Videos Like This:** Reverse-engineers a competitor/inspiration creator's hooks, pacing, and topics and adapts them into a 30-day plan for your niche.
- **100% Free-Tier Friendly APIs:**
  - **AI Engine:** Google Gemini (`gemini-2.5-flash`) via `GEMINI_API_KEY`
  - **YouTube Fetcher:** YouTube Data API v3 via `YOUTUBE_API_KEY` (channel stats + latest 18 videos/Shorts)
  - **Instagram Fetcher:** Apify Instagram Profile Scraper (`APIFY_API_TOKEN`) + **Manual Paste Fallback** (works even without Apify)
- **Clean Export:** Tabbed report viewer with **Copy Markdown** and **Download `.md`**.

---

## Local Setup & Run

1. **Create & activate a virtual environment (optional):**
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   ```
2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
3. **Configure environment variables:**
   Copy `.env.example` to `.env` and fill in your free keys:
   - `GEMINI_API_KEY` — from [Google AI Studio](https://aistudio.google.com/)
   - `YOUTUBE_API_KEY` — from [Google Cloud Console](https://console.cloud.google.com/) (enable **YouTube Data API v3**)
   - `APIFY_API_TOKEN` *(optional)* — from [Apify](https://apify.com/) ($5/month free credit)
4. **Start the server:**
   ```bash
   uvicorn main:app --reload --port 8000
   ```
   Open `http://localhost:8000` in your browser.

---

## Deploy on Render (Free Plan)

1. Push this folder to a **GitHub** repository.
2. Go to [render.com](https://render.com/) -> **New +** -> **Web Service** -> connect your GitHub repo.
3. Render will auto-detect `render.yaml`, or set manually:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
4. Under **Environment**, add:
   - `GEMINI_API_KEY`
   - `YOUTUBE_API_KEY`
   - `APIFY_API_TOKEN` *(optional)*
5. Click **Deploy Web Service**. Your app will be live in 2–3 minutes!
