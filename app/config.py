"""
Configurações centralizadas do projeto.

Este módulo carrega todas as variáveis de ambiente e constantes utilizadas
pela aplicação. Usa pydantic-settings para validação e type hints.
"""

import os
from pathlib import Path
from pydantic_settings import BaseSettings
from pydantic import Field


# Diretório raiz do projeto
BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """
    Configurações da aplicação carregadas do arquivo .env ou variáveis de ambiente.
    
    Todos os valores possuem defaults sensatos para desenvolvimento local.
    """
    
    # Configurações do Ollama
    ollama_base_url: str = Field(
        default="http://localhost:11434",
        description="URL base do servidor Ollama"
    )
    embedding_model: str = Field(
        default="nomic-embed-text",
        description="Modelo Ollama para embeddings"
    )
    llm_model: str = Field(
        default="llama3",
        description="Modelo Ollama para geração de respostas"
    )
    
    # Configurações do Chroma
    chroma_persist_dir: str = Field(
        default="./chroma_db",
        description="Diretório para persistência do Chroma"
    )
    collection_name: str = Field(
        default="rpg_documents",
        description="Nome da coleção no Chroma"
    )
    
    # Configurações de Ingestão
    data_dir: str = Field(
        default="./data",
        description="Diretório contendo os PDFs"
    )
    chunk_size: int = Field(
        default=1000,
        description="Tamanho dos chunks de texto"
    )
    chunk_overlap: int = Field(
        default=200,
        description="Overlap entre chunks"
    )
    
    # Configurações de Retrieval
    default_top_k: int = Field(
        default=5,
        description="Número padrão de documentos a recuperar"
    )
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
    
    def get_data_path(self) -> Path:
        """Retorna o Path absoluto do diretório de dados."""
        data_path = Path(self.data_dir)
        if not data_path.is_absolute():
            data_path = BASE_DIR / data_path
        return data_path
    
    def get_chroma_path(self) -> Path:
        """Retorna o Path absoluto do diretório do Chroma."""
        chroma_path = Path(self.chroma_persist_dir)
        if not chroma_path.is_absolute():
            chroma_path = BASE_DIR / chroma_path
        return chroma_path


# Instância global de configurações
settings = Settings()


# Lista de modelos esperados (usado pelo endpoint /models)
REQUIRED_MODELS = {
    "embedding": settings.embedding_model,
    "llm": settings.llm_model,
}
