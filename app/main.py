"""
API REST FastAPI para Chatbot de RPG com RAG.

Este módulo expõe as seguintes rotas:
- GET  /health      - Status da API e do vector store
- POST /ingest      - (Re)indexa todos os PDFs da pasta data/
- POST /chat        - Responde perguntas usando RAG
- GET  /models      - Lista status dos modelos Ollama
"""

import logging
from pathlib import Path
from typing import Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, validator

from app.config import settings, REQUIRED_MODELS
from app.ingest import ingest_pdfs
from app.chat import RAGChatbot, check_models_available


# Configuração de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# Instância global do chatbot (inicializada no lifespan)
chatbot: Optional[RAGChatbot] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Gerencia o ciclo de vida da aplicação.
    
    Inicializa o chatbot ao iniciar e faz cleanup ao encerrar.
    """
    global chatbot
    
    logger.info("=" * 60)
    logger.info("INICIANDO CHATBOT RPG API")
    logger.info("=" * 60)
    logger.info(f"Embedding Model: {settings.embedding_model}")
    logger.info(f"LLM Model: {settings.llm_model}")
    logger.info(f"Chroma Path: {settings.get_chroma_path()}")
    logger.info(f"Data Path: {settings.get_data_path()}")
    
    try:
        chatbot = RAGChatbot()
        logger.info("✓ Chatbot inicializado com sucesso")
    except Exception as e:
        logger.warning(f"⚠ Chatbot não pôde ser inicializado: {str(e)}")
        logger.warning("  A API vai iniciar, mas /chat pode falhar")
    
    logger.info("=" * 60)
    
    yield
    
    # Cleanup (se necessário)
    logger.info("Encerrando API...")


# Inicializa FastAPI
app = FastAPI(
    title="Chatbot RPG API",
    description="API REST para chatbot especializado em RPG usando RAG com Ollama e Chroma",
    version="1.0.0",
    lifespan=lifespan
)


# === CONFIGURAÇÃO DE CORS ===

# Origens permitidas (adicione outras se necessário)
origins = [
    "http://localhost:3000",      # React, Vue, Angular dev server
    "http://localhost:3001",      # Porta alternativa
    "http://127.0.0.1:3000",      # Localhost alternativo
    "http://127.0.0.1:3001",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,           # Origens permitidas
    allow_credentials=True,          # Permite cookies/auth
    allow_methods=["*"],             # Permite todos os métodos (GET, POST, etc)
    allow_headers=["*"],             # Permite todos os headers
)


# === MODELOS PYDANTIC ===

class ChatRequest(BaseModel):
    """Modelo de request para o endpoint /chat."""
    
    question: str = Field(
        ..., 
        description="Pergunta do usuário sobre o sistema de RPG",
        min_length=3,
        max_length=1000
    )
    top_k: int = Field(
        default=settings.default_top_k,
        description="Número de documentos a recuperar do vector store",
        ge=1,
        le=20
    )
    
    @validator('question')
    def question_must_not_be_empty(cls, v):
        """Valida que a pergunta não é apenas espaços em branco."""
        if not v or not v.strip():
            raise ValueError('A pergunta não pode estar vazia')
        return v.strip()


class ChatResponse(BaseModel):
    """Modelo de response para o endpoint /chat."""
    
    answer: str = Field(..., description="Resposta gerada pelo LLM")
    source_chunks: list = Field(..., description="Chunks recuperados com metadados e scores")
    model: str = Field(..., description="Nome do modelo LLM usado")
    elapsed_ms: int = Field(..., description="Tempo de processamento em milissegundos")
    top_k_used: int = Field(..., description="Quantidade de documentos efetivamente recuperados")


class IngestResponse(BaseModel):
    """Modelo de response para o endpoint /ingest."""
    
    status: str
    pdf_files: int
    total_pages: int
    total_chunks: int
    total_elapsed_seconds: float
    reset_performed: bool


class HealthResponse(BaseModel):
    """Modelo de response para o endpoint /health."""
    
    status: str
    api_version: str
    chroma_db_exists: bool
    chroma_db_path: str
    data_dir_exists: bool
    data_dir_path: str
    pdf_count: int


class ModelsResponse(BaseModel):
    """Modelo de response para o endpoint /models."""
    
    required_models: dict
    models_status: dict
    all_available: bool


# === ROTAS ===

@app.get(
    "/health",
    response_model=HealthResponse,
    summary="Status da API",
    description="Retorna informações sobre o estado da API, vector store e diretório de dados"
)
async def health_check():
    """
    Verifica o status da API e dos componentes principais.
    
    Returns:
        JSON com status da API, existência do Chroma DB e contagem de PDFs
    """
    chroma_path = settings.get_chroma_path()
    data_path = settings.get_data_path()
    
    # Conta PDFs no diretório
    pdf_count = 0
    if data_path.exists():
        pdf_count = len(list(data_path.glob("*.pdf")))
    
    return {
        "status": "healthy",
        "api_version": "1.0.0",
        "chroma_db_exists": chroma_path.exists(),
        "chroma_db_path": str(chroma_path),
        "data_dir_exists": data_path.exists(),
        "data_dir_path": str(data_path),
        "pdf_count": pdf_count
    }


@app.post(
    "/ingest",
    response_model=IngestResponse,
    summary="Indexa PDFs",
    description="Carrega todos os PDFs da pasta data/, divide em chunks e indexa no Chroma"
)
async def ingest_documents(reset: bool = False):
    """
    Executa a ingestão de todos os PDFs da pasta data/.
    
    Args:
        reset: Se True, remove a coleção existente antes de indexar
        
    Returns:
        JSON com estatísticas da ingestão (arquivos, páginas, chunks, tempo)
        
    Raises:
        HTTPException 500: Se ocorrer erro durante a ingestão
        HTTPException 404: Se não houver PDFs na pasta data/
    """
    try:
        logger.info(f"Endpoint /ingest chamado (reset={reset})")
        result = ingest_pdfs(reset=reset)
        return result
    
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Erro na ingestão: {error_msg}")
        
        # Retorna 404 se não encontrou PDFs
        if "Nenhum PDF encontrado" in error_msg:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=error_msg
            )
        
        # Outros erros são 500
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro durante a ingestão: {error_msg}"
        )


@app.post(
    "/chat",
    response_model=ChatResponse,
    summary="Chat com RAG",
    description="Responde perguntas sobre RPG usando RAG (retrieval + generation)"
)
async def chat_with_rag(request: ChatRequest):
    """
    Processa uma pergunta usando RAG e retorna a resposta.
    
    Args:
        request: Objeto com 'question' e 'top_k'
        
    Returns:
        JSON com resposta, sources (com scores), modelo usado e tempo
        
    Raises:
        HTTPException 503: Se o chatbot não estiver disponível
        HTTPException 400: Se a pergunta for inválida
        HTTPException 500: Se ocorrer erro durante o processamento
    """
    global chatbot
    
    if chatbot is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Chatbot não está disponível. Verifique os logs de inicialização."
        )
    
    try:
        logger.info(f"Pergunta recebida: {request.question[:100]}...")
        result = chatbot.chat(
            question=request.question,
            top_k=request.top_k
        )
        return result
    
    except ValueError as e:
        # Erros de validação (pergunta vazia, etc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Erro no chat: {error_msg}")
        
        # Se for erro de modelo não disponível, retorna 424
        if "ollama pull" in error_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_424_FAILED_DEPENDENCY,
                detail=error_msg
            )
        
        # Se for erro de coleção não encontrada, retorna 404
        if "não encontrada" in error_msg or "Execute a ingestão" in error_msg:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=error_msg
            )
        
        # Outros erros são 500
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao processar pergunta: {error_msg}"
        )


@app.get(
    "/models",
    response_model=ModelsResponse,
    summary="Status dos modelos",
    description="Verifica se os modelos Ollama necessários estão instalados"
)
async def get_models_status():
    """
    Lista os modelos Ollama requeridos e verifica se estão instalados.
    
    Returns:
        JSON com lista de modelos e status booleano de disponibilidade
    """
    try:
        models_status = check_models_available()
        all_available = all(models_status.values())
        
        return {
            "required_models": REQUIRED_MODELS,
            "models_status": models_status,
            "all_available": all_available
        }
    
    except Exception as e:
        logger.error(f"Erro ao verificar modelos: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Não foi possível conectar ao Ollama: {str(e)}"
        )


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Handler global para exceções não tratadas."""
    logger.error(f"Exceção não tratada: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Erro interno do servidor",
            "error": str(exc)
        }
    )


# Rota raiz
@app.get("/", summary="Informações da API")
async def root():
    """Retorna informações básicas sobre a API."""
    return {
        "name": "Chatbot RPG API",
        "version": "1.0.0",
        "description": "API para chatbot especializado em RPG usando RAG",
        "endpoints": {
            "health": "/health",
            "ingest": "/ingest",
            "chat": "/chat",
            "models": "/models",
            "docs": "/docs"
        }
    }


if __name__ == "__main__":
    import uvicorn
    
    logger.info("Iniciando servidor em modo debug...")
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
