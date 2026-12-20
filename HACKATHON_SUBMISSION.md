# Raha-AI — Hackathon Submission Materials

## 1. Project Summary

### Problem
Millions of travellers visit snowy or sub-zero destinations (such as Kashmir, Manali, Leh-Ladakh, Sikkim, Reykjavik, Banff, and Sapporo) for the first time each winter. Many underestimate wind chill, pack cotton or denim instead of moisture-wicking layers, bring the wrong footwear, struggle to find warming foods suited to their dietary preferences, and don't know basic cold-weather safety warning signs.

### Solution
**Raha-AI — Your Intelligent Winter Travel Companion** is a modular, privacy-first Python + Streamlit application backed by optional AWS services. It converts simple trip inputs (destination, month, duration, cold tolerance, and activities) into a clear, actionable winter preparation plan featuring:
- Personalized core clothing & three-layer system education
- Morning, afternoon, and night outfits + activity-specific gear
- Duration-scaled, interactive, downloadable packing checklists (Markdown / CSV / optional encrypted S3)
- **Ask Raha** conversational assistant (Amazon Bedrock Converse API with an honest, clearly labeled local fallback)
- **Food Near Me** with consent-gated verified places lookup (Geoapify / OpenStreetMap) and dietary-filtered general warm food suggestions
- Cold-weather safety tips and privacy-by-design session controls

### Innovation
- **Radical honesty & anti-hallucination design:** Every data source is visibly badged — never inventing live weather temperatures, restaurant ratings/prices, or disguising rule-based fallback text as generative AI.
- **Privacy-by-design defaults:** Zero passwords, zero GPS tracking, explicit opt-in area lookup, session-only chat memory, secret masking, and one-click session wipe.
- **Graceful AWS-ready architecture:** Uses Amazon Bedrock's unified Converse API, STS live identity verification, optional AES-256 S3 export, and a stateless Lambda handler ready for API Gateway.

### Impact
Helps first-time winter travellers stay warm, pack smarter, avoid avoidable cold-weather discomfort and gear mistakes, discover nourishing winter meals, and travel safely — all through an approachable, beginner-friendly interface.

---

## 2. Under-3-Minute Demo Script (~2 min 45 sec)

**[0:00 – 0:25] Hook & Problem**
- Show the **Home Dashboard** (`raha-ai`).
- *"Planning your first winter trip to Kashmir, Manali, or Iceland? Most first-timers pack cotton, skip windproof outer shells, and bring the wrong boots. Meet Raha-AI — your intelligent winter travel companion."*

**[0:25 – 0:55] Core Personalized Planner**
- Enter `Kashmir`, `January`, `5 days`, cold tolerance `Low`, activities `Sightseeing` + `Snow Activities`.
- Click **Generate Personalized Winter Plan**.
- Open **My Winter Preparation** — highlight the severity tier badge, *General Seasonal Guidance* vs *Verified Live Weather* badge, morning/afternoon/night outfits, and daily prep plan.

**[0:55 – 1:20] Layering & Interactive Packing Checklist**
- Briefly show **Clothing and Layering Guide** (3-layer system, thermal tips, extremity protection).
- Open **Winter Packing Checklist** — check off 2–3 items to show live progress bar, then point out **Download Markdown / CSV** (and optional **AWS S3 AES-256 export**).

**[1:20 – 1:55] Ask Raha Chatbot**
- Open **Ask Raha – AI Chatbot**.
- Click **"Is fleece enough for extreme cold?"** and then **"How many thermal sets should I pack for five days?"**.
- Point out the honest source badge (*Amazon Bedrock* when configured, or *Local Fallback Guide — Not Generative AI* when offline/unconfigured).

**[1:55 – 2:20] Food Near Me & Safety**
- Open **Food Near Me** — filter `Vegetarian` and show warm winter food suggestions (Kahwa, Thukpa, soups). Highlight the explicit opt-in consent checkbox for verified places API search (*zero invented restaurants or ratings*).
- Briefly click **Winter Safety Guide** (non-medical emergency awareness tips).

**[2:20 – 2:45] Privacy, AWS Verification & Close**
- Open **Privacy and Security** — show consent toggles, data inventory, **Verify AWS Identity (Live STS Call)** button, and one-click **Wipe Entire Session Data**.
- *"Raha-AI combines practical winter expertise, honest AI labeling, privacy-by-design, and clean AWS-ready architecture — so every first-time winter traveller can explore the cold with confidence."*

---

## 3. GitHub Repository Setup Checklist

Before pushing to a public GitHub repository:
1. Verify `.env` is NOT present or tracked (`.gitignore` already excludes `.env`, `.venv/`, `.aws/`, logs).
2. Run `pytest -v` and confirm all tests pass.
3. Initialize git and push:
   ```powershell
   git init
   git add .
   git status   # Confirm no secrets or .env appear!
   git commit -m "Initial Raha-AI winter travel companion hackathon submission"
   git branch -M main
   git remote add origin https://github.com/<your-username>/raha-ai.git
   git push -u origin main
   ```

---

## 4. Disclosure

- Developed with AI coding assistance for application structure, documentation, and testing.
- Verified external APIs and AWS services are optional and only execute when credentials/network access are present; all fallbacks are transparently labeled.
