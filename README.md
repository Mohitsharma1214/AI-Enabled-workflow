# Crypto Viral Content AI Generator

A simple AI-powered workflow that collects high-engagement crypto content, extracts viral patterns, and generates creator-ready ideas for Instagram, YouTube, and Twitter.

This repo is prepared to match the assignment requirements end-to-end.

## What It Does

1. Collects content from:
- YouTube search results
- Reddit subreddit posts
- Twitter/X search
- Crypto news/blog RSS feeds (CoinDesk, Cointelegraph, Decrypt)

2. Scores and filters by engagement

3. Identifies patterns:
- Viral hooks
- Popular topics
- Narrative types

4. Generates ideas:
- 5 Instagram reel ideas
- 3 YouTube video ideas
- 3 Twitter thread ideas

5. Bonus:
- Includes short script outlines in fallback generation

## Tech Stack

- Python
- snscrape
- youtube-search-python
- pandas-ready JSON outputs
- Ollama (optional local LLM)

## Setup

1. Create and activate a virtual environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Optional: copy env template:

```bash
copy .env.example .env
```

4. Optional (for local LLM generation):
- Install Ollama
- Pull a model:

```bash
ollama pull llama3.2
```

## Run

```bash
python main.py
```

Optional custom run:

```bash
python main.py --youtube-query "bitcoin etf" --reddit-subreddit "CryptoCurrency" --twitter-limit 80
```

With explicit source volumes:

```bash
python main.py --youtube-limit 30 --reddit-limit 40 --twitter-limit 60 --news-limit 30
```

## Next.js Frontend

A complete frontend is available in `frontend/` with:
- Interactive controls for source queries and limits
- API route to trigger the Python pipeline
- Idea cards for Instagram, YouTube, and Twitter

### Frontend setup

```bash
cd frontend
npm install
copy .env.local.example .env.local
npm run dev
```

Open `http://localhost:3000`.

When you click **Generate Ideas**, the frontend calls `/api/generate`, runs `python main.py` from the project root, and then displays results from `data/viral_ideas_output.json`.

If `python` is not available in your shell path, set `PYTHON_CMD` in `.env.local` to your interpreter path.

## Output Files

Generated in the `data/` folder:
- `youtube_data.json`
- `reddit_data.json`
- `twitter_data.json`
- `news_data.json`
- `viral_ideas_output.json`
- `viral_ideas_report.md`

## Demo Video Guide (3-5 minutes)

1. Explain problem and objective.
2. Show data collection from 4 sources (YouTube, Reddit, X, news/blogs).
3. Show pattern extraction output.
4. Show generated ideas and report file.
5. Show bonus script outlines.

## Assignment Mapping

- Step 1 (Collect viral data): Implemented via source collectors and engagement-focused filtering.
- Step 2 (Identify patterns): Implemented in `src/analysis.py` for hooks, topics, and narrative patterns.
- Step 3 (Generate ideas): Implemented in `src/generator.py` with exact output counts (5/3/3).
- Bonus: Script outlines are included in fallback generation and report output.

## Deliverables Checklist

1. Demo video (3-5 minutes): use the script in `docs/DEMO_SCRIPT.md`.
2. Code repository: push this repo to GitHub.
3. Run instructions: see `docs/RUN_INSTRUCTIONS.md`.
4. Submission: add your shareable GitHub/Drive link and ensure "Anyone with the link can view".

## Demo Video File Location

- Local upload folder for your video file: `submission/demo-video/`
- Recommended filename: `demo-video.mp4`
- For final submission, upload this video to Drive/OneDrive and share the public view link.

## Notes

- No Reddit API key is required in this version.
- If Ollama is unavailable, the app falls back to deterministic idea generation.
