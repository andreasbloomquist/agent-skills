"""Payloads the React panel renders. Sent as the `panel_state` custom event."""
from typing import Literal
from pydantic import BaseModel


class PanelState(BaseModel):
    kind: Literal["flights", "hotels"]
    query: dict
    rows: list[dict]
    error: str | None = None
    retryable: bool = False
