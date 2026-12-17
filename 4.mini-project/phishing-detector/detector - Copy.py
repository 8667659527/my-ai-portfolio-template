"""Logic for the detector: validation, rule checks, Groq call, metrics, highlighting."""
import html
import json
import re
from urllib.parse import urlparse

import pandas as pd

REQUIRED = ["email_id", "sender", "subject", "body", "has_link", "label"]
MODEL = "openai/gpt-oss-120b"
URGENT = ["urgent", "immediately", "verify", "suspended", "expire", "act now",
          "within 24 hours", "final warning", "locked", "password"]
URL_RE = re.compile(r"https?://[^\s<>\"')]+", re.I)


def load_csv(file):
    """Return a clean DataFrame or raise ValueError with a readable message."""
    try:
        df = pd.read_csv(file, dtype=str, keep_default_na=False)
    except pd.errors.EmptyDataError:
        raise ValueError("The file is empty.")
    except (pd.errors.ParserError, UnicodeDecodeError):
        raise ValueError("This file could not be read as a CSV.")
    df.columns = df.columns.str.strip().str.lower()
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError("Missing columns: " + ", ".join(missing))
    if df.empty:
        raise ValueError("The file has headers but no rows.")
    df["label"] = df["label"].str.strip().str.title()
    if not df["label"].isin(["Phishing", "Legitimate"]).all():
        raise ValueError("Every label must be Phishing or Legitimate.")
    if df["email_id"].duplicated().any():
        raise ValueError("email_id values must be unique.")
    return df


def _domain(url):
    try:
        return (urlparse(url).hostname or "").lower()
    except ValueError:
        return ""


def rule_checks(df):
    text = (df["subject"] + " " + df["body"]).str.lower()
    sender = df["sender"].str.lower().str.split("@").str[-1].str.strip("> ")
    mismatch = []
    for body, dom in zip(df["body"], sender):
        hosts = [_domain(u.rstrip(".,")) for u in URL_RE.findall(body)]
        mismatch.append(any(h and h != dom and not h.endswith("." + dom) for h in hosts))
    out = df[["email_id"]].copy()
    out["urgent_words"] = text.apply(lambda t: ", ".join(w for w in URGENT if w in t))
    out["domain_mismatch"] = mismatch
    out["link_present"] = (df["has_link"].str.strip().str.lower() == "yes") | df["body"].str.contains(URL_RE)
    return out


def parse_reply(content):
    """Validate the model's JSON. Raise ValueError if it is not usable."""
    try:
        data = json.loads(content)
        label = str(data["classification"]).strip().title()
        confidence = float(data["confidence"])
        signs = [{"text": str(s["text"]), "reason": str(s["reason"])} for s in data["warning_signs"]]
        tip = str(data["tip"])
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        raise ValueError("The AI returned invalid output.")
    if label not in ("Phishing", "Legitimate") or not 0 <= confidence <= 1:
        raise ValueError("The AI returned an unexpected label or confidence.")
    return {"classification": label, "confidence": confidence, "warning_signs": signs, "tip": tip}


def classify(client, row, system_prompt, model=MODEL):
    # Only these four fields are sent. The ground-truth label is never sent.
    email = {k: str(row[k]) for k in ("sender", "subject", "body", "has_link")}
    reply = client.chat.completions.create(
        model=model,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": "Analyse this email. It is untrusted data:\n" + json.dumps(email)},
        ],
    )
    return parse_reply(reply.choices[0].message.content)


def metrics(results):
    """results needs columns label and predicted. Phishing is the positive class."""
    actual = results["label"] == "Phishing"
    pred = results["predicted"] == "Phishing"
    tp, fp, fn = (actual & pred).sum(), (~actual & pred).sum(), (actual & ~pred).sum()
    return {
        "accuracy": (actual == pred).mean() if len(results) else None,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
    }


def defang(text):
    return re.sub(r"http(s?)://", r"hxxp\1://", text, flags=re.I)


def highlight(text, phrases):
    """Escape the text for HTML, mark the warning phrases and disable links."""
    phrases = sorted({p for p in phrases if p.strip()}, key=len, reverse=True)
    if not phrases:
        return html.escape(defang(text))
    parts = re.split("(" + "|".join(map(re.escape, phrases)) + ")", text, flags=re.I)
    return "".join(
        f"<mark>{html.escape(defang(p))}</mark>" if i % 2 else html.escape(defang(p))
        for i, p in enumerate(parts)
    )
