"""Paralel çalıştırıcı testleri için süreçler arası taşınabilir (modül düzeyinde) sahte hedef fonksiyonu."""
import os
import time


def fake_run_target(row, cache_dir):
    time.sleep(0.2)
    return {"kepid": int(row["kepid"]), "kepoi_name": row["kepoi_name"], "detected": True, "status": "ADAY",
            "error": None, "runtime_s": 0.2, "pid": os.getpid(), "cache_dir": None if cache_dir is None else str(cache_dir)}
