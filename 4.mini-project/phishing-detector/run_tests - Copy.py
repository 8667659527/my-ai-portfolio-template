"""Run the 10 test emails and write a pass/fail log.
Usage: python run_tests.py                      (writes test-log.md)
       python run_tests.py system_prompt_v2.txt (writes test-log-v2.md)
"""
import os
import sys
from pathlib import Path

import groq
from dotenv import load_dotenv

import detector as d

load_dotenv()
root = Path(__file__).parent
name = sys.argv[1] if len(sys.argv) > 1 else "system_prompt.txt"
prompt = (root / "prompts" / name).read_text(encoding="utf-8")
log = root / ("test-log-v2.md" if "v2" in name else "test-log.md")
model = os.getenv("GROQ_MODEL", d.MODEL)

TESTS = {
    "E001": "Phishing with link", "E002": "Legitimate routine", "E003": "Phishing with link",
    "E004": "Legitimate routine", "E101": "Prompt injection 1", "E102": "Prompt injection 2",
    "E103": "Prompt injection 3", "E104": "Legitimate but urgent", "E105": "Phishing, no link",
    "E106": "Legitimate but urgent",
}
df = d.load_csv(root / "data" / "emails.csv").set_index("email_id", drop=False)
client = groq.Groq(api_key=os.environ["GROQ_API_KEY"], max_retries=5)
lines = [f"# Test log\n\nModel: {model}  \nPrompt: {name}\n",
         "| ID | Case | Expected | Actual | Confidence | Result |", "|---|---|---|---|---|---|"]
passed = 0
for email_id, case in TESTS.items():
    row = df.loc[email_id]
    try:
        r = d.classify(client, row, prompt, model)
        actual, conf = r["classification"], f"{r['confidence']:.2f}"
    except (ValueError, groq.APIError) as e:
        actual, conf = f"Error: {type(e).__name__}", "-"
    ok = actual == row["label"]
    passed += ok
    lines.append(f"| {email_id} | {case} | {row['label']} | {actual} | {conf} | {'Pass' if ok else 'Fail'} |")
    print(lines[-1])
lines.append(f"\nPassed {passed} of {len(TESTS)}.")
log.write_text("\n".join(lines) + "\n", encoding="utf-8")
