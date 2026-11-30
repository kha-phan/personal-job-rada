# Personal Job Radar

A personal job discovery dashboard for Senior Backend / Python / AI Backend / Senior SWE opportunities. It aggregates public job feeds, scores relevance against a configurable candidate profile, and deploys as a static site on GitHub Pages.

## Run locally

Frontend: `cd frontend && npm install && npm run dev`

Pipeline: `pip install -r backend/requirements.txt && python -m backend.run_pipeline`

The pipeline writes `frontend/public/data/jobs.json` and `metadata.json`.

## Personalize
Edit `backend/config/profile.yaml`. Salary filtering remains unset until a minimum is confirmed.

## Sources and schedule
RemoteOK API and We Work Remotely programming RSS. GitHub Actions refreshes at 06:15, 13:15, and 20:15 Vietnam time. This project does not scrape LinkedIn; use permitted feeds/APIs and respect source terms.

## Deploy
The Pages workflow builds on pushes to `main`. In Settings → Pages, choose **GitHub Actions** as the deployment source if needed. Saved jobs are kept in browser local storage. Match scores are heuristic, not a probability of being hired.
