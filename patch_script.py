
from pathlib import Path
path = Path( server/main.py)
text = path.read_text()
old_import = 'from openai import OpenAI'
if old_import not in text:
    raise SystemExit('import stub not found')
text = text.replace(old_import, 'from openai import BadRequestError, OpenAI', 1)
