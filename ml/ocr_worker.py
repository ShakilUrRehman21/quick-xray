"""Run in the backend environment. Read images over stdin without touching the ledger."""
import base64
import contextlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from parsers import PARSERS
from parsers.common import extract_image_document, parse_invoice_text


def predict(content):
    document = extract_image_document(content)
    text = document.text
    boxes = document.diagnostics.boxes if '--layout' in sys.argv else []
    items, *_, total = parse_invoice_text(text)
    return dict(boxes=boxes, text=text, total=total, names=[item.raw_name for item in items],
                recognized=any(parser.can_parse(text) for parser in PARSERS))


if __name__ == "__main__":
    if '--limit-threads' in sys.argv:
        # Keep CPU use bounded in the offline dataset worker.
        from rapidocr_onnxruntime import utils
        from onnxruntime import SessionOptions

        def options():
            settings = SessionOptions()
            settings.intra_op_num_threads = 3
            return settings

        utils.SessionOptions = options
    for line in sys.stdin.buffer:
        try:
            with contextlib.redirect_stdout(sys.stderr):
                result = predict(base64.b64decode(line))
        except Exception as exc:
            result = {"error": type(exc).__name__}
        print(json.dumps(result), flush=True)
