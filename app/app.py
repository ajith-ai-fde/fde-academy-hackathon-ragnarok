"""LaneSure Claims Desk: entry point kept from the RAGnarök kit.

Run (from the repository folder):
       pip install -r app/requirements.txt
       python app/app.py                   # http://127.0.0.1:8000/ask and /docs
Test:  python tools/runner.py --url http://127.0.0.1:8000/ask --questions scenarios/questions.jsonl --out answers.jsonl
       python tools/score.py --scorecard SCORECARD.md

The service itself lives in the `app` package (app/server.py). Run as a script, Python puts this folder first on
sys.path, where this very file would shadow the package, so the repository root is put first instead.
"""
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if __name__ == "__main__":
    sys.path[0] = _ROOT
    sys.modules.pop("app", None)

    import uvicorn

    from app.server import app

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), workers=1, log_level="info")
