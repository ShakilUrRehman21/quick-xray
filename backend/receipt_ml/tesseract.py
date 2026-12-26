from collections import defaultdict
from io import BytesIO
import os
from pathlib import Path
import shutil
import subprocess

def recognize(image, data_dir, timeout=30):
    binary = shutil.which('tesseract') or str(Path(os.environ.get('ProgramFiles', '')) /
                                              'Tesseract-OCR' / 'tesseract.exe')
    buf = BytesIO()
    image.convert('RGB').save(buf, format='PNG')
    cmd = [binary, 'stdin', 'stdout', '--tessdata-dir', str(data_dir / 'tessdata'),
           '-l', 'eng+hin+kan', '--oem', '1', '--psm', '6', '-c', 'tessedit_create_tsv=1']
    result = subprocess.run(cmd, input=buf.getvalue(), capture_output=True,
                            env=dict(os.environ, OMP_THREAD_LIMIT='1'), timeout=timeout)
    if result.returncode or b'Failed loading language' in result.stderr:
        raise RuntimeError(result.stderr.decode(errors='replace'))
    lines = defaultdict(list)
    for row in result.stdout.decode('utf8').splitlines():
        cols = row.split('\t', 11)
        if len(cols) != 12 or cols[0] != '5' or not cols[11].strip():
            continue
        x, y, w, h = map(int, cols[6:10])
        lines[tuple(cols[1:5])].append([x, y, x+w, y+h, cols[11], float(cols[10])])
    return list(lines.values())
