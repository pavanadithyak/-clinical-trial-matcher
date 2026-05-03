# Clinical Trial Matcher MCP

MCP Superpower for the Prompt Opinion platform. Matches patients to recruiting
clinical trials using FHIR R4 patient context and ClinicalTrials.gov API v2.

## Tools (5)
- match_trials_for_patient — auto-match via SHARP patient context
- search_trials — free-form search by condition + location
- get_trial_details — full protocol by NCT ID
- get_patient_summary — demographics + active conditions
- explain_trial_eligibility — plain-language eligibility breakdown

## Local run
pip install -r requirements.txt
python main.py
# Health: http://localhost:8000/health
# MCP SSE: http://localhost:8000/sse

## Environment variables
| Variable | Default | Description |
|---|---|---|
| PORT | 8000 | Server port |
| FHIR_BASE_URL | https://r4.smarthealthit.org | FHIR server |
| DEMO_MODE | false | Use fixture patient (no FHIR needed) |

## Demo FHIR patient
Patient ID: smart-1288992 on https://r4.smarthealthit.org
Set DEMO_MODE=true to bypass FHIR entirely for reliable demo recording.

## Deploy to Render.com
Runtime: Docker | Port: 8000 | Add env var DEMO_MODE=false for prod.

## Register on Prompt Opinion
URL: https://your-app.onrender.com/sse | Enable SHARP context toggle.
