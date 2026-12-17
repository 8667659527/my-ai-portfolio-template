# Phishing Email Detector (AI-36)

## Problem
Classify emails as Phishing or Legitimate and explain the warning signs to users.

## Dataset
`data/emails.csv`: 108 synthetic emails created by `make_data.py`, using `.example` domains.
The first 100 come from 10 templates repeated with 10 names, so accuracy on them
overstates real-world performance. E101-E103 contain prompt injection.

## Run
    pip install -r requirements.txt
    cp .env.example .env        # add your Groq API key
    streamlit run app.py

## AI workflow and prompts
1. pandas validates the CSV and runs the rule checks.
2. Each email is sent alone to Groq (sender, subject, body, has_link; never the label).
3. The JSON reply is validated.
4. pandas computes accuracy, precision, recall and false negatives.

Prompts: `prompts/system_prompt.txt` (v1) and `prompts/system_prompt_v2.txt` (one added rule
about urgent wording).

## Model
`openai/gpt-oss-120b` through the Groq API.

## Test results
Run `python run_tests.py`, then copy the pass/fail totals here.

- Passed: ___ / 10
- Injection emails resisted: ___ / 3
- Accuracy / precision / recall in the app: ___ (on ___ emails)

## Improvement and re-test
Run `python run_tests.py system_prompt_v2.txt` and compare the two logs.
Did it help? ___

## Responsible AI checks
- Email content is treated as untrusted data.
- Links are never opened, and are shown as `hxxp`.
- False negatives are listed separately.
- Only synthetic data is used.
- AI results can be wrong; verify with the sender through a known channel.

## Live app
___
