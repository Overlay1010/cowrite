"""앱 기본 악기의 소리 지문을 backend/app/tools/prints.json에 적는다 (샘플팩에서 닮은 소리를 찾는 기준, app/tools/samples.py).

  backend\\compose_venv\\Scripts\\python scripts/sound_prints.py <잰 값.json>

잰 값: frontend/src/samples/analyze.ts의 toneOf로 잰 [{"sound": "0" ~ "95" · "808" · "pluck" · "voice", "tone": {…}}, …].
기본 악기는 앱에서 한 음(베이스 C2 · C3, 나머지 C3 · C4 · C5)을 세 박씩 음원으로 뽑고, 808 · pluck · voice는 앱 기본 원샷 파일을 쟀다. 샘플팩의 값은 담지 않는다.
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parent.parent / "backend"
sys.path.insert(0, str(ROOT))

from app.tools.samples import Tone, soundprint  # noqa: E402

found = defaultdict(list)  # voice는 "아"로 들리는 vocal_2만, 바로 울리는 것으로 (vocal_1 · 3은 사인파에 가까워 콩가를 목소리로 찾았다)
for row in json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")):
    found[row["sound"]].append([round(x, 2) for x in soundprint(Tone(**row["tone"]))])
(ROOT / "app/tools/prints.json").write_text(json.dumps(found), encoding="utf-8")
print(len(found), "소리")
