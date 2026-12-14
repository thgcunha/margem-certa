from typing import Literal

from pydantic import BaseModel


class Saude(BaseModel):
    status: Literal["ok"] = "ok"
