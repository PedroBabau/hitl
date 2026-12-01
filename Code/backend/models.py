from pydantic import BaseModel
from typing import Optional, List, Any
from enum import Enum

class RefactorRequest(BaseModel):
    code: str
    max_tokens: Optional[int] = 1024

class RefactorResponse(BaseModel):
    success: bool
    original_code: str
    refactored_code: Optional[str] = None
    analysis: Optional[Any] = None  # Sem análise estática
    processing_time: float
    error: Optional[str] = None
    confidence_level: float  # 0-1, baseado nas mudanças