"""샘플팩의 멜로디 미디를 읽어 준다. 저장하지 않는다 — 결과는 브라우저의 샘플팩에 담긴다 (frontend/src/samples/library.ts)."""

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.midi_io.convert import MidiParseError
from app.midi_io.phrase import phrase_of
from app.models.phrase import Phrase

router = APIRouter(prefix="/samples", tags=["samples"])
MAX_FILES, MAX_BYTES = 20, 512 * 1024  # 멜로디 하나짜리 미디는 몇 KB다


@router.post("/phrases", response_model=list[Phrase | None])
async def read_phrases(files: list[UploadFile] = File(...)) -> list[Phrase | None]:
    """파일마다 멜로디 하나. 멜로디가 없는 파일(드럼 · 화음뿐 · 못 읽는 것)은 null"""
    if len(files) > MAX_FILES:
        raise HTTPException(413, {"code": "too_many_files", "message": f"한 번에 {MAX_FILES}개까지 읽을 수 있습니다."})
    out: list[Phrase | None] = []
    for f in files:
        data = await f.read(MAX_BYTES + 1)
        try:
            out.append(await run_in_threadpool(phrase_of, data, (f.filename or "").rsplit(".", 1)[0]) if len(data) <= MAX_BYTES else None)
        except MidiParseError:
            out.append(None)
    return out
