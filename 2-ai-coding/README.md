# 2-ai-coding

Streamlit app that uses Groq to read invoice text and record them in `log.md`.

## Run locally
1. `pip install -r requirements.txt`
2. Get an API key from https://console.groq.com/keys
3. `streamlit run file_extract.py`
4. Open http://localhost:8501, enter the key, type or copy in an invoice paragraph and click Extract.

You can set `GROQ_API_KEY` as an environment variable instead of typing it. Do not commit your key to GitHub.
