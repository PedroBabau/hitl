import os
import re
import time
import logging
from logging.handlers import RotatingFileHandler
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from dotenv import load_dotenv

from models import RefactorRequest, RefactorResponse
from ollama_client import refatorar_codigo_ollama

# ============================================
# CARREGAR VARIÁVEIS DE AMBIENTE
# ============================================
load_dotenv()

OLLAMA_URL = os.getenv("OLLAMA_HOST", "http://localhost:11434/api/generate")
MAX_CODE_LENGTH = int(os.getenv("MAX_CODE_LENGTH", 5000))
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", 8000))
RATE_LIMIT = os.getenv("RATE_LIMIT", "10/minute")

# ============================================
# CONFIGURAR LOGGING
# ============================================
log_formatter = logging.Formatter(
    '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Log para ficheiro (com rotação)
file_handler = RotatingFileHandler(
    'app.log',
    maxBytes=10*1024*1024,  # 10MB
    backupCount=5
)
file_handler.setFormatter(log_formatter)

# Log para console
console_handler = logging.StreamHandler()
console_handler.setFormatter(log_formatter)

# Configurar logger
logger = logging.getLogger(__name__)
logger.addHandler(file_handler)
logger.addHandler(console_handler)
logger.setLevel(logging.INFO)

# ============================================
# CONFIGURAR FASTAPI
# ============================================
app = FastAPI(
    title="Secure Code Refactor API",
    description="AI-powered code refactoring with Secure by Design principles",
    version="1.0.0"
)

# ============================================
# CONFIGURAR RATE LIMITER
# ============================================
limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# ============================================
# CORS (RESTRITO PARA PRODUÇÃO)
# ============================================
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5500",
        "http://127.0.0.1:5500",
        "https://hitl-3jqj4t4lo-pedro-7ff1.vercel.app/",  # Adicionar domínio de produção
        "https://hitl-rouge.vercel.app/",    # Se usar Vercel
        "http://127.0.0.1:4040",  # Para ngrok ou tunelamento local
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST"],  # Apenas métodos necessários
    allow_headers=["Content-Type", "Authorization"],  # Headers necessários
)

# ============================================
# FUNÇÃO DE SANITIZAÇÃO DE INPUT
# ============================================
def sanitize_code_input(code: str, max_length: int = MAX_CODE_LENGTH) -> Optional[str]:
    """
    Sanitiza o input do utilizador para prevenir:
    - Código excessivamente longo (ataque DoS)
    - Caracteres potencialmente perigosos
    - Injeção de código
    """
    if not code:
        return None

    # Verificar comprimento máximo
    if len(code) > max_length:
        logger.warning(f"Código demasiado longo: {len(code)} caracteres (máx: {max_length})")
        return None

    # Remover caracteres de controlo perigosos (nulos, etc.)
    sanitized = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', code)

    # Remover múltiplas linhas vazias consecutivas (para limpeza)
    sanitized = re.sub(r'\n\s*\n\s*\n', '\n\n', sanitized)

    # Remover espaços em branco no início e fim
    sanitized = sanitized.strip()

    return sanitized

# ============================================
# FUNÇÃO DE VALIDAÇÃO DE INPUT (EXTRA)
# ============================================
def validate_code_input(code: str) -> bool:
    """
    Valida se o código é seguro para processamento.
    Verifica se contém padrões potencialmente perigosos.
    """
    # Padrões de código malicioso a bloquear
    dangerous_patterns = [
        r'__import__\s*\(',           # Import dinâmico
        r'eval\s*\(',                 # Eval
        r'exec\s*\(',                 # Exec
        r'compile\s*\(',              # Compile
        r'os\.system\s*\(',           # System call
        r'subprocess\.',              # Subprocess
        r'__builtins__',              # Acesso a builtins
        r'globals\s*\(',              # Globals
        r'locals\s*\(',               # Locals
        r'__class__',                 # Class access
        r'__subclasses__',            # Subclasses access
    ]

    for pattern in dangerous_patterns:
        if re.search(pattern, code, re.IGNORECASE):
            logger.warning(f"Código bloqueado por padrão perigoso: {pattern}")
            return False

    return True

# ============================================
# ENDPOINTS
# ============================================

@app.get("/")
async def root():
    return {
        "message": "Secure Code Refactor API",
        "version": "1.0.0",
        "model": "qwen2.5-coder:3b",
        "endpoints": {
            "/refactor": "POST - Refatorar código Python (rate limit: 10/minuto)",
            "/health": "GET - Verificar status"
        }
    }

@app.get("/health")
async def health_check():
    """Verifica se o Ollama está a responder."""
    try:
        import httpx
        async with httpx.AsyncClient() as client:
            response = await client.get("http://localhost:11434/api/tags", timeout=5.0)
            return {
                "status": "online",
                "ollama": response.status_code == 200,
                "model": "qwen2.5-coder:3b",
                "timestamp": datetime.now().isoformat()
            }
    except Exception as e:
        logger.error(f"Erro no health check: {e}")
        return {
            "status": "degraded",
            "ollama": False,
            "timestamp": datetime.now().isoformat()
        }

@app.post("/refactor", response_model=RefactorResponse)
@limiter.limit(RATE_LIMIT)  # Rate limit aplicado
async def refactor_endpoint(request: RefactorRequest, request_obj: Request):
    """
    Endpoint principal de refatoração com:
    - Sanitização de input
    - Validação de segurança
    - Rate limiting
    - Logging completo
    """
    start_time = time.time()
    client_ip = request_obj.client.host

    # ============================================
    # 1. SANITIZAR INPUT
    # ============================================
    clean_code = sanitize_code_input(request.code)
    if clean_code is None:
        logger.warning(f"Input rejeitado (tamanho) de {client_ip}")
        return RefactorResponse(
            success=False,
            original_code=request.code[:100] + "... (truncado)",
            refactored_code=None,
            processing_time=time.time() - start_time,
            error=f"Código inválido ou demasiado longo (máx. {MAX_CODE_LENGTH} caracteres)",
            confidence_level=0.0
        )

    # ============================================
    # 2. VALIDAR INPUT (SEGURANÇA)
    # ============================================
    if not validate_code_input(clean_code):
        logger.warning(f"Código com padrões perigosos bloqueado de {client_ip}")
        return RefactorResponse(
            success=False,
            original_code=clean_code[:100] + "... (truncado)",
            refactored_code=None,
            processing_time=time.time() - start_time,
            error="Código contém padrões potencialmente perigosos",
            confidence_level=0.0
        )

    # ============================================
    # 3. LOG DO PEDIDO
    # ============================================
    logger.info(f"Pedido de refatoração - IP: {client_ip} - Tamanho: {len(clean_code)} caracteres")

    try:
        # ============================================
        # 4. REFATORAR CÓDIGO
        # ============================================
        resultado = await refatorar_codigo_ollama(
            codigo=clean_code,
            max_tokens=request.max_tokens
        )

        if not resultado["success"]:
            logger.error(f"Erro na refatoração de {client_ip}: {resultado.get('error')}")
            return RefactorResponse(
                success=False,
                original_code=clean_code,
                refactored_code=None,
                processing_time=time.time() - start_time,
                error=resultado.get("error", "Erro desconhecido na refatoração"),
                confidence_level=0.0
            )

        codigo_refatorado = resultado["refactored_code"]

        # Calcular confiança baseada nas mudanças
        confidence = calculate_confidence(clean_code, codigo_refatorado)

        processing_time = time.time() - start_time
        logger.info(f"Refatoração concluída - IP: {client_ip} - Tempo: {processing_time:.2f}s - Confiança: {confidence:.2f}")

        return RefactorResponse(
            success=True,
            original_code=clean_code,
            refactored_code=codigo_refatorado,
            analysis=None,
            processing_time=processing_time,
            error=None,
            confidence_level=confidence
        )

    except Exception as e:
        processing_time = time.time() - start_time
        logger.error(f"Erro crítico na refatoração de {client_ip}: {str(e)}")
        return RefactorResponse(
            success=False,
            original_code=clean_code,
            refactored_code=None,
            processing_time=processing_time,
            error=f"Erro interno: {str(e)}",
            confidence_level=0.0
        )

# ============================================
# FUNÇÃO AUXILIAR DE CONFIANÇA
# ============================================
def calculate_confidence(original: str, refactored: str) -> float:
    """
    Calcula um nível de confiança baseado nas mudanças feitas.
    """
    # Se não houve mudanças, confiança baixa
    if original.strip() == refactored.strip():
        return 0.3

    # Se o código mudou, confiança média-alta
    original_len = len(original.split('\n'))
    refactored_len = len(refactored.split('\n'))

    # Muita mudança pode indicar boa refatoração
    if abs(refactored_len - original_len) > 10:
        return 0.8
    elif abs(refactored_len - original_len) > 5:
        return 0.7
    else:
        return 0.6

# ============================================
# EXECUÇÃO
# ============================================
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=API_HOST,
        port=API_PORT,
        reload=False  # Desativar reload em produção
    )
