"""샘플팩의 멜로디 미디에서 뽑은 네 마디 멜로디 (app/midi_io/phrase.py)"""

from pydantic import BaseModel, Field

CELLS = 64  # 네 마디의 16분 칸


class Phrase(BaseModel):
    tempo: float | None = Field(default=None, gt=0, le=400, description="파일 이름에 적힌 템포. 모르면 None")
    tonic: int = Field(ge=0, le=11)
    mode: str = Field(pattern="^(major|minor)$")
    notes: list[tuple[int, int, int]] = Field(min_length=4, max_length=CELLS, description="[(네 마디 안 16분 칸, 누르는 칸, 음)]")
    under: list[tuple[int, int, int, int]] = Field(default_factory=list, max_length=CELLS * 6, description="같은 사람이 멜로디 밑에서 친 화음 · 왼손 [(칸, 누르는 칸, 음, 그때 코드의 근음)]. 한 줄만 있는 미디는 빈 목록")
