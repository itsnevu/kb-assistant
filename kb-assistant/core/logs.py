"""Knowledge log: filter, ekspor, analisis pertanyaan tak terjawab, cakupan harian."""
from __future__ import annotations

import io
import json
import re
from collections import Counter

import pandas as pd

from core import index, store

COLUMNS = ["ts", "question", "rewritten", "answered", "confidence", "mode", "provider", "latency_ms",
           "n_hits", "top_doc", "feedback", "feedback_note", "session_id", "message_id", "id"]


def dataframe(logs: list[dict] | None = None) -> pd.DataFrame:
    logs = store.list_logs() if logs is None else logs
    df = pd.DataFrame(logs, columns=COLUMNS + ["filters"])
    if not df.empty:
        df["ts"] = pd.to_datetime(df["ts"], utc=True)
    return df


def filter_logs(df: pd.DataFrame, text: str = "", status: str = "Semua", feedback: str = "Semua",
                date_from=None, date_to=None) -> pd.DataFrame:
    if df.empty:
        return df
    out = df
    if text:
        out = out[out["question"].str.contains(re.escape(text), case=False, na=False)]
    if status == "Terjawab":
        out = out[out["answered"]]
    elif status == "Tak terjawab":
        out = out[~out["answered"]]
    if feedback == "👍 Positif":
        out = out[out["feedback"] > 0]
    elif feedback == "👎 Negatif":
        out = out[out["feedback"] == 0]
    elif feedback == "Tanpa feedback":
        out = out[out["feedback"].isna()]
    if date_from:
        out = out[out["ts"].dt.date >= date_from]
    if date_to:
        out = out[out["ts"].dt.date <= date_to]
    return out


def to_csv(df: pd.DataFrame) -> bytes:
    d = df.copy()
    if "ts" in d and not d.empty:
        d["ts"] = d["ts"].astype(str)
    if "filters" in d:
        d["filters"] = d["filters"].apply(lambda x: json.dumps(x, ensure_ascii=False))
    buf = io.StringIO()
    d.to_csv(buf, index=False)
    return buf.getvalue().encode("utf-8-sig")


def to_json(df: pd.DataFrame) -> bytes:
    d = df.copy()
    if "ts" in d and not d.empty:
        d["ts"] = d["ts"].astype(str)
    d = d.astype(object).where(pd.notna(d), None)
    return json.dumps(d.to_dict(orient="records"), ensure_ascii=False, indent=2).encode("utf-8")


def _norm(q: str) -> str:
    return " ".join(index.tokenize(q)) or q.lower().strip()


def gap_key(question: str) -> str:
    return _norm(question)[:200]


def unanswered(limit: int = 5, include_closed: bool = False) -> list[dict]:
    """Kelompokkan pertanyaan tak terjawab (yang mirip digabung), urut frekuensi.

    Setiap kelompok membawa status penanganan celah (Terbuka/Ditugaskan/Selesai/Diabaikan) dan pemiliknya.
    Celah berstatus Selesai/Diabaikan disembunyikan kecuali include_closed=True.
    """
    logs = [l for l in store.list_logs() if not l["answered"]]
    tracked = store.list_gaps()
    groups: dict[str, dict] = {}
    for l in logs:
        key = gap_key(l["question"])
        gap = tracked.get(key, {})
        g = groups.setdefault(key, {"key": key, "question": l["question"], "count": 0, "last": l["ts"], "best_conf": 0.0,
                                    "status": gap.get("status", "Terbuka"), "owner": gap.get("owner", ""),
                                    "note": gap.get("note", "")})
        g["count"] += 1
        g["last"] = max(g["last"], l["ts"])
        g["best_conf"] = max(g["best_conf"], l["confidence"] or 0)
    out = [g for g in groups.values() if include_closed or g["status"] not in ("Selesai", "Diabaikan")]
    return sorted(out, key=lambda g: (g["count"], g["last"]), reverse=True)[:limit]


def gap_terms(limit: int = 12) -> list[tuple[str, int]]:
    """Kata kunci yang paling sering muncul di pertanyaan tak terjawab = celah pengetahuan."""
    c = Counter()
    for l in store.list_logs():
        if not l["answered"]:
            c.update(set(index.tokenize(l["question"])))
    return c.most_common(limit)


def coverage_daily() -> pd.DataFrame:
    df = dataframe()
    if df.empty:
        return pd.DataFrame(columns=["Terjawab", "Tak terjawab"])
    df["tanggal"] = df["ts"].dt.tz_convert("Asia/Jakarta").dt.date
    g = df.groupby("tanggal")["answered"].agg(Terjawab="sum", total="count")
    g["Tak terjawab"] = g["total"] - g["Terjawab"]
    return g[["Terjawab", "Tak terjawab"]].astype(int)
