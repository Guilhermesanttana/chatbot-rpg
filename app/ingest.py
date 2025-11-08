"""
Módulo de ingestão de documentos PDF para o vector store Chroma.

Este módulo é responsável por:
1. Carregar PDFs da pasta data/
2. Extrair e limpar o texto
3. Dividir em chunks com overlap
4. Gerar embeddings usando Ollama
5. Armazenar no Chroma com persistência local
"""

import logging
import time
from pathlib import Path
from typing import List, Dict, Any
from pypdf import PdfReader
import chromadb
from chromadb.config import Settings as ChromaSettings
import ollama

from app.config import settings


# Configuração de logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class PDFLoader:
    """Carrega e extrai texto de arquivos PDF."""
    
    @staticmethod
    def load_pdf(pdf_path: Path) -> List[Dict[str, Any]]:
        """
        Carrega um PDF e extrai o texto página por página.
        
        Args:
            pdf_path: Caminho para o arquivo PDF
            
        Returns:
            Lista de dicionários com texto, número de página e metadados
            
        Raises:
            Exception: Se houver erro ao ler o PDF
        """
        try:
            reader = PdfReader(str(pdf_path))
            documents = []
            
            for page_num, page in enumerate(reader.pages, start=1):
                text = page.extract_text()
                
                # Limpa espaços em branco excessivos e normaliza
                text = " ".join(text.split())
                
                if text.strip():  # Só adiciona se tiver conteúdo
                    documents.append({
                        "text": text,
                        "page": page_num,
                        "source": pdf_path.name,
                        "total_pages": len(reader.pages)
                    })
            
            logger.info(f"✓ Carregado {pdf_path.name}: {len(documents)} páginas")
            return documents
            
        except Exception as e:
            logger.error(f"✗ Erro ao carregar {pdf_path.name}: {str(e)}")
            raise


class TextSplitter:
    """Divide textos longos em chunks menores com overlap."""
    
    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200):
        """
        Inicializa o splitter.
        
        Args:
            chunk_size: Tamanho máximo de cada chunk em caracteres
            chunk_overlap: Quantidade de caracteres de overlap entre chunks
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
    
    def split_text(self, text: str) -> List[str]:
        """
        Divide um texto em chunks com overlap.
        
        Usa separadores naturais (parágrafos, sentenças) quando possível.
        
        Args:
            text: Texto a ser dividido
            
        Returns:
            Lista de chunks de texto
        """
        if len(text) <= self.chunk_size:
            return [text]
        
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + self.chunk_size
            
            # Se não é o último chunk, tenta quebrar em ponto final ou espaço
            if end < len(text):
                # Procura por ponto final seguido de espaço
                last_period = text.rfind(". ", start, end)
                if last_period != -1 and last_period > start + self.chunk_size // 2:
                    end = last_period + 1
                else:
                    # Procura por espaço
                    last_space = text.rfind(" ", start, end)
                    if last_space != -1 and last_space > start + self.chunk_size // 2:
                        end = last_space
            
            chunks.append(text[start:end].strip())
            start = end - self.chunk_overlap
        
        return chunks
    
    def split_documents(self, documents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Divide uma lista de documentos em chunks preservando metadados.
        
        Args:
            documents: Lista de documentos com texto e metadados
            
        Returns:
            Lista expandida de chunks com metadados preservados
        """
        chunked_docs = []
        
        for doc in documents:
            text_chunks = self.split_text(doc["text"])
            
            for chunk_idx, chunk in enumerate(text_chunks):
                chunked_doc = doc.copy()
                chunked_doc["text"] = chunk
                chunked_doc["chunk_index"] = chunk_idx
                chunked_doc["total_chunks"] = len(text_chunks)
                chunked_docs.append(chunked_doc)
        
        return chunked_docs


class ChromaIndexer:
    """Gerencia a indexação de documentos no Chroma com embeddings do Ollama."""
    
    def __init__(self):
        """Inicializa o cliente Chroma e verifica conexão com Ollama."""
        self.chroma_path = settings.get_chroma_path()
        self.chroma_path.mkdir(parents=True, exist_ok=True)
        
        # Cliente Chroma com persistência local
        self.client = chromadb.PersistentClient(
            path=str(self.chroma_path),
            settings=ChromaSettings(anonymized_telemetry=False)
        )
        
        self.collection_name = settings.collection_name
        self.embedding_model = settings.embedding_model
        
        logger.info(f"Chroma inicializado em: {self.chroma_path}")
    
    def _generate_embedding(self, text: str) -> List[float]:
        """
        Gera embedding para um texto usando Ollama.
        
        Args:
            text: Texto para gerar embedding
            
        Returns:
            Vetor de embedding
            
        Raises:
            Exception: Se o modelo não estiver disponível
        """
        try:
            response = ollama.embeddings(
                model=self.embedding_model,
                prompt=text
            )
            return response["embedding"]
        except Exception as e:
            logger.error(f"Erro ao gerar embedding: {str(e)}")
            raise Exception(
                f"Não foi possível gerar embedding. "
                f"Certifique-se que o modelo '{self.embedding_model}' "
                f"está instalado: ollama pull {self.embedding_model}"
            )
    
    def reset_collection(self):
        """Remove e recria a coleção (útil para reindexação completa)."""
        try:
            self.client.delete_collection(name=self.collection_name)
            logger.info(f"Coleção '{self.collection_name}' removida")
        except:
            pass  # Coleção não existe
    
    def index_documents(self, documents: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Indexa uma lista de documentos no Chroma.
        
        Args:
            documents: Lista de documentos com texto e metadados
            
        Returns:
            Dicionário com estatísticas da indexação
        """
        if not documents:
            return {"status": "error", "message": "Nenhum documento para indexar"}
        
        # Cria ou obtém a coleção
        collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"description": "Documentos de RPG indexados"}
        )
        
        logger.info(f"Indexando {len(documents)} chunks...")
        start_time = time.time()
        
        # Prepara dados para batch insert
        ids = []
        texts = []
        embeddings = []
        metadatas = []
        
        for idx, doc in enumerate(documents):
            doc_id = f"{doc['source']}_p{doc['page']}_c{doc.get('chunk_index', 0)}"
            ids.append(doc_id)
            texts.append(doc["text"])
            
            # Gera embedding
            embedding = self._generate_embedding(doc["text"])
            embeddings.append(embedding)
            
            # Metadados (Chroma exige tipos primitivos)
            metadata = {
                "source": doc["source"],
                "page": doc["page"],
                "chunk_index": doc.get("chunk_index", 0),
                "total_chunks": doc.get("total_chunks", 1),
            }
            metadatas.append(metadata)
            
            if (idx + 1) % 10 == 0:
                logger.info(f"  Processados {idx + 1}/{len(documents)} chunks")
        
        # Adiciona tudo de uma vez
        collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas
        )
        
        elapsed = time.time() - start_time
        
        stats = {
            "status": "success",
            "chunks_indexed": len(documents),
            "collection_name": self.collection_name,
            "elapsed_seconds": round(elapsed, 2),
            "embedding_model": self.embedding_model
        }
        
        logger.info(f"✓ Indexação concluída em {elapsed:.2f}s")
        return stats


def ingest_pdfs(reset: bool = False) -> Dict[str, Any]:
    """
    Função principal de ingestão: carrega PDFs, divide em chunks e indexa.
    
    Args:
        reset: Se True, remove a coleção existente antes de indexar
        
    Returns:
        Dicionário com estatísticas da ingestão
        
    Raises:
        Exception: Se não houver PDFs ou ocorrer erro crítico
    """
    logger.info("=" * 60)
    logger.info("INICIANDO INGESTÃO DE DOCUMENTOS")
    logger.info("=" * 60)
    
    start_time = time.time()
    
    # 1. Localiza PDFs
    data_path = settings.get_data_path()
    pdf_files = list(data_path.glob("*.pdf"))
    
    if not pdf_files:
        error_msg = f"Nenhum PDF encontrado em {data_path}"
        logger.error(error_msg)
        raise Exception(error_msg)
    
    logger.info(f"Encontrados {len(pdf_files)} PDFs em {data_path}")
    
    # 2. Carrega PDFs
    all_documents = []
    for pdf_path in pdf_files:
        try:
            docs = PDFLoader.load_pdf(pdf_path)
            all_documents.extend(docs)
        except Exception as e:
            logger.warning(f"Pulando {pdf_path.name}: {str(e)}")
    
    if not all_documents:
        raise Exception("Nenhum documento válido foi carregado")
    
    logger.info(f"Total de páginas carregadas: {len(all_documents)}")
    
    # 3. Divide em chunks
    splitter = TextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap
    )
    chunked_documents = splitter.split_documents(all_documents)
    logger.info(f"Documentos divididos em {len(chunked_documents)} chunks")
    
    # 4. Indexa no Chroma
    indexer = ChromaIndexer()
    
    if reset:
        logger.info("Modo RESET ativado: removendo coleção existente")
        indexer.reset_collection()
    
    index_stats = indexer.index_documents(chunked_documents)
    
    # 5. Estatísticas finais
    total_elapsed = time.time() - start_time
    
    result = {
        "status": "success",
        "pdf_files": len(pdf_files),
        "total_pages": len(all_documents),
        "total_chunks": len(chunked_documents),
        "index_stats": index_stats,
        "total_elapsed_seconds": round(total_elapsed, 2),
        "reset_performed": reset
    }
    
    logger.info("=" * 60)
    logger.info(f"INGESTÃO CONCLUÍDA EM {total_elapsed:.2f}s")
    logger.info(f"  PDFs: {result['pdf_files']}")
    logger.info(f"  Páginas: {result['total_pages']}")
    logger.info(f"  Chunks: {result['total_chunks']}")
    logger.info("=" * 60)
    
    return result


if __name__ == "__main__":
    # Para testes diretos
    try:
        result = ingest_pdfs(reset=True)
        print("\nResultado:", result)
    except Exception as e:
        print(f"\nErro: {str(e)}")
