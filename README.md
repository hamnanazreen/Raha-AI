# ❄️ Raha-AI — Your Intelligent Winter Travel Companion

**AWS Winter Hackathon Project**

Raha-AI is a modular, privacy-first Python & Streamlit web application designed to help **first-time winter travellers** prepare confidently for cold and snowy destinations — covering clothing layers, thermal wear, footwear, duration-based packing checklists, warm food discovery, Ask Raha conversational guidance, and cold-weather safety.

---

## ✨ Key Features

1. **Home Dashboard** — Winter-themed overview, KPI cards, and quick trip planner.
2. **My Winter Preparation** — Personalized seasonal recommendations based on destination, travel month, trip duration, cold tolerance (`Low` / `Medium` / `High`), and planned activities (`Sightseeing`, `Hiking`, `Snow Activities`, `Photography`, `Local Markets & Cafes`, `Skiing / Snowboarding`). Includes morning/afternoon/night outfits, activity-specific gear, daily prep plans, and optional verified live weather lookup.
3. **Clothing and Layering Guide** — Clear breakdown of the three-layer system (Base, Mid, Outer), thermal wear best practices, and hands/feet/face/ears protection.
4. **Winter Packing Checklist** — Interactive duration-scaled packing checklist with progress tracking, essential shopping checklist, and **Markdown (`.md`) / CSV (`.csv`) downloads** (plus optional encrypted AWS S3 export).
5. **Ask Raha – AI Chatbot** — Friendly session-based winter travel assistant powered by **Amazon Bedrock** when AWS credentials and model access are configured, with a clearly labeled **rule-based local fallback** when AWS is unavailable.
6. **Food Near Me** — Manual destination/area search with explicit opt-in consent for verified restaurant lookups (**Geoapify Places API** or **OpenStreetMap Nominatim + Overpass**), plus dietary-filtered (`All`, `Vegetarian`, `Non-Vegetarian`, `Vegan`) general warm winter meal, soup, and beverage suggestions.
7. **Winter Safety Guide** — Daily cold-weather safety, first-time snow precautions, and emergency warning signs (educational preparedness guidance only — never medical diagnosis).
8. **Privacy and Security** — Consent toggles, data inventory, session clearing, preference deletion controls, transparent privacy policy, and live AWS STS verification button.
9. **About Raha-AI** — Project vision, honest AWS architecture overview, and AI development disclosure.

---

## 🛡️ Honesty & Privacy Principles

- **No fabricated live data:** Raha-AI never invents live weather temperatures, restaurant names, ratings, prices, addresses, or opening hours.
- **Clear source labeling:** Every section displays badges distinguishing *General Seasonal Guidance* from *Verified Live Weather*, *Local Fallback Guide* from *Amazon Bedrock*, and *General Food Suggestions* from *Verified Places API Listings*.
- **No fake AI:** Predefined local fallback responses are explicitly labeled `(Rule-Based — Not Generative AI)`.
- **Minimal, session-only data:** No passwords, payment details, legal IDs, or precise GPS coordinates are collected. Chat history stays in temporary session memory only by default.
- **Compliance notice:** Raha-AI applies privacy-by-design practices inside the app but does not claim formal GDPR/CCPA/SOC 2 certification without independent review.

---

## 🧱 Project Structure

```text
raha-ai/
├── app.py                   # Streamlit UI (all 9 sections + winter theme)
├── config.py                # Safe environment config & feature flags
├── recommendations.py       # Layering, gear, packing, safety & weather API
├── chatbot.py               # Ask Raha (Amazon Bedrock + honest local fallback)
├── food_recommendations.py  # Food Near Me (Geoapify / OSM + general food ideas)
├── privacy.py               # Consent toggles, masking, validation & deletion
├── aws_integration.py       # boto3 (Bedrock Converse, STS verify, optional S3)
├── lambda_handler.py        # Companion stateless AWS Lambda + API Gateway handler
├── tests/
│   └── test_raha_ai.py      # Automated pytest + Streamlit AppTest suite
├── requirements.txt
├── .env.example
├── .gitignore
├── HACKATHON_SUBMISSION.md  # Project summary & <3-minute demo script
└── README.md
```

---

## 🏗️ Architecture

```mermaid
flowchart LR
    U[Traveller Browser] --> ST[Streamlit UI<br/>app.py]
    ST --> REC[recommendations.py]
    ST --> CHAT[chatbot.py]
    ST --> FOOD[food_recommendations.py]
    ST --> PRIV[privacy.py]
    CHAT --> AWS[aws_integration.py<br/>boto3]
    AWS -->|When configured| BR[Amazon Bedrock<br/>Converse API]
    AWS -->|Optional export| S3[Amazon S3<br/>AES-256 Private Bucket]
    AWS -->|Live check| STS[AWS STS<br/>GetCallerIdentity]
    REC -->|Optional, verified| WX[Open-Meteo /<br/>OpenWeatherMap]
    FOOD -->|Consent-gated| PL[Geoapify /<br/>OpenStreetMap]
    APIGW[API Gateway<br/>Optional] --> LMB[lambda_handler.py]
    LMB --> REC
```

---

## 🚀 Installation & Running Locally

### 1. Clone the repository
```bash
git clone <your-github-repo-url>
cd raha-ai
```

### 2. Create a virtual environment & install dependencies
**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Configure optional environment variables
Copy `.env.example` to `.env` (never commit `.env` to GitHub!):
```bash
cp .env.example .env
```

### 4. Run the application
```bash
streamlit run app.py
```

### 5. Run automated tests
```bash
pytest -v
```

---

## ☁️ AWS Integration & Deployment Notes

Raha-AI uses the standard `boto3` credential provider chain (IAM Role, `aws configure`, or environment variables) — **no AWS keys are ever hardcoded**.

| Service | Role | Status |
|---|---|---|
| **Amazon Bedrock** | Powers Ask Raha generative replies (`converse` API) | Implemented in `aws_integration.py`. Requires AWS credentials + model access enabled (e.g., `amazon.nova-lite-v1:0` in `us-east-1`). Falls back honestly to local guide when unconfigured. |
| **AWS STS** | Verifies live AWS credentials | Implemented (`verify_aws_identity()`) and exposed as a button on the **Privacy and Security** page. |
| **Amazon S3** | Optional encrypted export of packing checklists | Implemented (`ServerSideEncryption="AES256"`). Enabled only when `AWS_S3_BUCKET` is set. |
| **AWS Lambda + API Gateway** | Optional stateless REST API for generating plans | Code ready in `lambda_handler.py` with unit tests. Deploy manually with an IAM execution role if desired. |
| **Amazon DynamoDB** | Not provisioned by default | Deliberately omitted to minimize stored user data and avoid unnecessary costs. |

### Minimal IAM Policy (Least Privilege for Bedrock + Optional S3)
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["bedrock:InvokeModel", "bedrock:Converse"],
      "Resource": "arn:aws:bedrock:us-east-1::foundation-model/amazon.nova-lite-v1:0"
    },
    {
      "Effect": "Allow",
      "Action": ["s3:PutObject"],
      "Resource": "arn:aws:s3:::YOUR-PRIVATE-RAHA-BUCKET/raha-ai-checklists/*"
    }
  ]
}
```

> **Verification Status Notice:** In environments without configured AWS credentials or Bedrock model access, Raha-AI explicitly reports `AWS Credentials Not Configured` and routes Ask Raha to the labeled Local Fallback Guide. Test live Bedrock/S3 calls inside your AWS account before claiming live cloud execution.

---

## 🤖 AI Development & External Services Disclosure

- **AI Development Assistance:** This hackathon project was built with AI coding assistance for scaffolding, modular design, documentation, and unit test creation.
- **External Services (optional, gracefully degraded):**
  - Amazon Bedrock & S3 (via `boto3`, when configured by the user)
  - Open-Meteo / OpenWeatherMap (for verified live weather when reachable)
  - Geoapify Places API / OpenStreetMap Nominatim + Overpass (for verified restaurant lookup after explicit user consent)
