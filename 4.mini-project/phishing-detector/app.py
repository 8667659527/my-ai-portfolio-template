import os
from pathlib import Path

import groq
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

import detector as d

load_dotenv()
PROMPT = (Path(__file__).parent / "prompts" / "system_prompt.txt").read_text(encoding="utf-8")


def setting(name, default=""):
    try:
        if name in st.secrets:
            return st.secrets[name]
    except FileNotFoundError:
        pass
    return os.getenv(name, default)


st.set_page_config(page_title="Phishing Email Detector", layout="wide")
st.title("Phishing Email Detector")
st.caption("Upload synthetic data only. Links are never opened.")

upload = st.file_uploader("Upload emails.csv", type="csv")
if not upload:
    st.info("Upload a CSV to begin. A sample is in data/emails.csv.")
    st.stop()
try:
    df = d.load_csv(upload)
except ValueError as e:

    st.error(str(e))
    st.stop()
    if upload is None:
     st.info("Please upload a file to continue.")
     st.stop()

# Forget old results when a different file is uploaded.
if st.session_state.get("file_id") != upload.file_id:
    st.session_state.file_id = upload.file_id
    st.session_state.results = {}
results = st.session_state.results

preview = df.copy()
for column in ("sender", "subject", "body"):
    preview[column] = preview[column].map(d.defang)
st.subheader("Data preview")
st.dataframe(preview, hide_index=True)

rules = d.rule_checks(df)
st.subheader("Rule checks")
a, b, c = st.columns(3)
a.metric("Emails with urgent words", int((rules["urgent_words"] != "").sum()))
b.metric("Domain mismatches", int(rules["domain_mismatch"].sum()))
c.metric("Emails with links", int(rules["link_present"].sum()))
st.dataframe(rules, hide_index=True)

st.subheader("AI classification")
ids = st.multiselect("Emails to analyse (leave empty to take the next unanalysed ones)", df["email_id"])
count = st.number_input("How many, if none are picked", 1, len(df), min(10, len(df)))

if st.button("Analyse"):
    key = setting("GROQ_API_KEY")
    if not key:
        st.error("GROQ_API_KEY is not set. Add it to .env or Streamlit Secrets.")
        st.stop()
    client = groq.Groq(api_key=key, max_retries=5)
    todo = df[df["email_id"].isin(ids)] if ids else df[~df["email_id"].isin(results)].head(int(count))
    if todo.empty:
        st.info("Every email has already been analysed.")
    else:
        bar = st.progress(0.0)
        failed = []
        for n, (_, row) in enumerate(todo.iterrows(), 1):
            try:
                results[row["email_id"]] = d.classify(client, row, PROMPT, setting("GROQ_MODEL", d.MODEL))
            except ValueError as e:
                failed.append(f"{row['email_id']}: {e}")
            except groq.AuthenticationError:
                st.error("Groq rejected the API key.")
                break
            except groq.RateLimitError:
                st.warning("Groq rate limit reached. Wait a minute, then press Analyse again.")
                break
            except groq.APIError as e:
                failed.append(f"{row['email_id']}: API error ({type(e).__name__})")
            bar.progress(n / len(todo))
        if failed:
            st.warning("Some emails were not classified:\n\n" + "\n".join(f"- {f}" for f in failed))

if not results:
    st.info("No AI results yet.")
    st.stop()

pred = pd.DataFrame(
    [{"email_id": k, "predicted": v["classification"], "confidence": v["confidence"]} for k, v in results.items()]
)
merged = df[["email_id", "subject", "label"]].merge(pred, on="email_id")
merged["subject"] = merged["subject"].map(d.defang)

st.subheader(f"Results ({len(merged)} of {len(df)} emails analysed)")
for col, (name, value) in zip(st.columns(3), d.metrics(merged).items()):
    col.metric(name.title(), "n/a" if value is None else f"{value:.1%}")
st.dataframe(merged, hide_index=True)

missed = merged[(merged["label"] == "Phishing") & (merged["predicted"] == "Legitimate")]
st.subheader(f"False negatives: {len(missed)}")
if missed.empty:
    st.success("No phishing email was marked legitimate among those analysed.")
else:
    st.error("These phishing emails were missed. This is the costly error.")
    st.dataframe(missed, hide_index=True)
st.download_button("Download results", merged.to_csv(index=False), "results.csv", "text/csv")

st.subheader("Email viewer")
chosen = st.selectbox("Pick an analysed email", list(results))
row = df[df["email_id"] == chosen].iloc[0]
result = results[chosen]
phrases = [s["text"] for s in result["warning_signs"]]
st.markdown(f"**{result['classification']}** ({result['confidence']:.0%} confidence)")
for title, column in (("From", "sender"), ("Subject", "subject"), ("Body", "body")):
    st.markdown(
        f"<div style='white-space:pre-wrap'><b>{title}:</b> {d.highlight(row[column], phrases)}</div>",
        unsafe_allow_html=True,
    )
st.markdown("**Warning signs (JSON)**")
st.json(result["warning_signs"])
st.markdown("**What to check**")
st.text(d.defang(result["tip"]))

import streamlit as st
from email import policy
from email.parser import BytesParser

st.title("Phishing Email Detector")   # keep only one title line

uploaded = st.file_uploader("Upload an email", type=["eml", "txt"])
pasted = st.text_area("Or paste the email text", height=200)

email_text = pasted

if uploaded is not None:
    data = uploaded.getvalue()
    if uploaded.name.lower().endswith(".eml"):
        msg = BytesParser(policy=policy.default).parsebytes(data)
        body = msg.get_body(preferencelist=("plain", "html"))
        content = body.get_content() if body else ""
        email_text = f"{msg['subject'] or ''}\n{content}"
    else:
        email_text = data.decode("utf-8", errors="ignore")

if st.button("Check email"):
    if not email_text.strip():
        st.warning("Upload a file or paste some text first.")
    else:
        st.info("Email received. Connect your detection code here.")
        # result = your_predict_function(email_text)
        # st.write(result)