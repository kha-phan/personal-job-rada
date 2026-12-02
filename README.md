# Personal Job Radar

A personal job discovery dashboard for Senior Backend / Python / AI Backend / Senior SWE opportunities.

## Live dashboard

https://kha-phan.github.io/personal-job-rada/

## Data pipeline

The scheduled GitHub Actions pipeline refreshes public job-board feeds at **06:15, 13:15 and 20:15 Vietnam time**. Current connectors include RemoteOK, We Work Remotely, Remotive, Arbeitnow and Himalayas, plus configurable Greenhouse, Lever and Ashby public boards.

The feed is normalized, deduplicated by canonical job URL, scored against `backend/config/profile.yaml`, and published to `frontend/public/data/jobs.json`. A source failure is recorded in `metadata.json`; the workflow keeps the last published feed if all sources fail.

## Run locally

```bash
pip install -r backend/requirements.txt
python -m backend.run_pipeline
cd frontend && npm install && npm run dev
```

## Personalize

Edit `backend/config/profile.yaml` to tune target roles, skills, locations and exclusions. Salary threshold is intentionally unset until configured. Add verified public board identifiers in `backend/config/companies.yaml`.

## Deploy

GitHub Pages should use **GitHub Actions** as its source (Repository Settings → Pages). Saved jobs are stored in this browser's local storage. Match scores are explainable relevance heuristics, not hiring probabilities. The app does not scrape LinkedIn or bypass access controls.
