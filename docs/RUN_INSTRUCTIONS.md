# Run Instructions

## Prerequisites

- Python 3.10+
- Node.js 18+
- npm
- Optional: Ollama for local LLM generation

## Backend Setup (Windows PowerShell)

1. Open terminal at project root.
2. (Recommended) Conda option:
   - `conda create -n ai-workflow python=3.11 -y`
   - `conda activate ai-workflow`
3. Alternative virtual environment option:
   - `python -m venv .venv`
4. Activate virtual environment (if using venv):
   - `.\.venv\Scripts\Activate.ps1`
5. Install dependencies:
   - `pip install -r requirements.txt`
6. Optional environment file:
   - `Copy-Item .env.example .env`

## Run Pipeline

- Default run:
  - `python main.py`
- Custom run example:
  - `python main.py --youtube-query "bitcoin etf" --reddit-subreddit "CryptoCurrency" --twitter-limit 80`

## Frontend Setup

1. Go to frontend folder:
   - `cd frontend`
2. Install frontend dependencies:
   - `npm install`
3. Optional frontend env file:
   - `Copy-Item .env.local.example .env.local`
4. Start app:
   - `npm run dev`
5. Open browser:
   - `http://localhost:3000`

## Expected Outputs

After generation, check:
- `data/youtube_data.json`
- `data/reddit_data.json`
- `data/twitter_data.json`
- `data/news_data.json`
- `data/viral_ideas_output.json`
- `data/viral_ideas_report.md`

## Submission-Ready Deliverables

- Demo video file (local): `submission/demo-video/demo-video.mp4`
- Code repository: GitHub link to this project
- Run instructions: this document and README

## Troubleshooting

- If `python` command is not found in frontend API execution, set `PYTHON_CMD` in frontend `.env.local`.
- If Ollama is unavailable, the app will use fallback generation.
