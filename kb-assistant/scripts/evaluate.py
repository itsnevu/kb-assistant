"""Evaluasi kualitas retrieval di folder data sementara (data asli tidak tersentuh).

Jalankan: python scripts/evaluate.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["KB_DATA_DIR"] = tempfile.mkdtemp(prefix="kb-eval-")

from core import config, evaluate, index  # noqa: E402
from scripts import seed  # noqa: E402


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    seed.load()
    index.refresh()
    thr = config.load_config()["threshold"]
    r = evaluate.run(thr)
    print(f"Set uji: {r['n_in']} pertanyaan dalam domain + {r['n_out']} luar domain · ambang {thr}")
    print(f"Hit@1 {r['hit1']:.1%} · Hit@3 {r['hit3']:.1%} · MRR {r['mrr']:.3f}")
    print(f"Dalam domain diterima {r['recall_threshold']:.1%} · luar domain ditolak {r['reject_rate']:.1%} · "
          f"akurasi ambang {r['accuracy']:.1%} · {r['seconds']} dtk")
    print("\nSapuan ambang:")
    for row in evaluate.sweep():
        print("  " + " · ".join(f"{k} {v}" for k, v in row.items()))
    misses = [x for x in r["rows"] if x["Peringkat"] != 1]
    if misses:
        print("\nBelum di peringkat 1:")
        for x in misses:
            print(f"  - {x['Pertanyaan']} → peringkat {x['Peringkat']}")


if __name__ == "__main__":
    main()
