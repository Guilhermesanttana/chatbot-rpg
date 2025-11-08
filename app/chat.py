"""
Módulo de chat com RAG (Retrieval-Augmented Generation).

Este módulo implementa a pipeline completa de RAG:
1. Recebe uma pergunta do usuário
2. Gera embedding da pergunta usando Ollama
3. Busca documentos similares no Chroma (retrieval)
4. Monta um prompt com contexto recuperado
5. Gera resposta usando LLM do Ollama
6. Retorna resposta + sources com scores
"""

import logging
import time
from typing import List, Dict, Any, Optional
import chromadb
from chromadb.config import Settings as ChromaSettings
import ollama

from app.config import settings


# Configuração de logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RAGChatbot:
    """Chatbot com RAG usando Chroma + Ollama."""
    
    def __init__(self):
        """Inicializa o chatbot, conectando ao Chroma e validando modelos."""
        self.chroma_path = settings.get_chroma_path()
        
        # Cliente Chroma
        self.client = chromadb.PersistentClient(
            path=str(self.chroma_path),
            settings=ChromaSettings(anonymized_telemetry=False)
        )
        
        self.collection_name = settings.collection_name
        self.embedding_model = settings.embedding_model
        self.llm_model = settings.llm_model
        
        logger.info(f"RAG Chatbot inicializado")
        logger.info(f"  Embedding model: {self.embedding_model}")
        logger.info(f"  LLM model: {self.llm_model}")
    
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
    
    def _retrieve_documents(
        self, 
        query: str, 
        top_k: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Recupera documentos relevantes do Chroma baseado na query.
        
        Args:
            query: Pergunta do usuário
            top_k: Número de documentos a recuperar
            
        Returns:
            Lista de documentos com texto, metadados e score de similaridade
            
        Raises:
            Exception: Se a coleção não existir ou estiver vazia
        """
        try:
            collection = self.client.get_collection(name=self.collection_name)
        except Exception as e:
            raise Exception(
                f"Coleção '{self.collection_name}' não encontrada. "
                f"Execute a ingestão primeiro: POST /ingest"
            )
        
        # Gera embedding da query
        query_embedding = self._generate_embedding(query)
        
        # Busca documentos similares
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            include=["documents", "metadatas", "distances"]
        )
        
        if not results["documents"] or not results["documents"][0]:
            return []
        
        # Formata resultados
        documents = []
        for idx, (doc_text, metadata, distance) in enumerate(zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0]
        )):
            # Converte distância em score de similaridade (0-1, maior é melhor)
            # Chroma usa distância L2, então invertemos
            similarity_score = 1 / (1 + distance)
            
            documents.append({
                "text": doc_text,
                "document": metadata.get("source", "unknown"),
                "page": metadata.get("page", 0),
                "chunk_index": metadata.get("chunk_index", 0),
                "score": round(similarity_score, 4),
                "distance": round(distance, 4)
            })
        
        return documents
    
    def _build_prompt(self, query: str, context_docs: List[Dict[str, Any]]) -> str:
        """
        Constrói o prompt para o LLM com contexto recuperado.
        
        Args:
            query: Pergunta do usuário
            context_docs: Documentos recuperados do vector store
            
        Returns:
            Prompt formatado para o LLM
        """
        # Monta o contexto com os documentos recuperados
        context_parts = []
        for idx, doc in enumerate(context_docs, 1):
            context_parts.append(
                f"[Documento {idx} - {doc['document']}, página {doc['page']}]\n"
                f"{doc['text']}\n"
            )
        
        context = "\n".join(context_parts)
        
        # Prompt otimizado para RPG
        prompt = f"""Você é um assistente especializado em sistemas de RPG Cyberpunk Red. 
Sua função é responder perguntas com base EXCLUSIVAMENTE nas informações fornecidas nos documentos abaixo.

CONTEXTO DOS DOCUMENTOS:
{context}

PERGUNTA DO USUÁRIO:
{query}

INSTRUÇÕES:
- Responda de forma clara, objetiva e precisa
- Use APENAS as informações dos documentos fornecidos
- Se a informação não estiver nos documentos, diga "Não encontrei essa informação nos documentos disponíveis"
- Cite a fonte quando relevante (ex: "De acordo com o documento X, página Y...")
- Mantenha o foco em regras, mecânicas e aspectos do RPG
- Use linguagem descolada e temática de Cyberpunk Red
- Evite respostas genéricas ou vagas

RESPOSTA:"""
        
        return prompt
    
    def _generate_response(self, prompt: str) -> str:
        """
        Gera resposta usando o LLM do Ollama.
        
        Args:
            prompt: Prompt completo com contexto
            
        Returns:
            Texto da resposta gerada
            
        Raises:
            Exception: Se o modelo não estiver disponível
        """
        try:
            response = ollama.generate(
                model=self.llm_model,
                prompt=prompt,
                stream=False
            )
            return response["response"].strip()
        except Exception as e:
            logger.error(f"Erro ao gerar resposta: {str(e)}")
            raise Exception(
                f"Não foi possível gerar resposta. "
                f"Certifique-se que o modelo '{self.llm_model}' "
                f"está instalado: ollama pull {self.llm_model}"
            )
    
    def chat(
        self, 
        question: str, 
        top_k: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Processa uma pergunta usando RAG e retorna a resposta.
        
        Args:
            question: Pergunta do usuário
            top_k: Número de documentos a recuperar (usa default se None)
            
        Returns:
            Dicionário com resposta, sources, modelo usado e tempo de execução
        """
        if not question or not question.strip():
            raise ValueError("A pergunta não pode estar vazia")
        
        if top_k is None:
            top_k = settings.default_top_k
        
        logger.info(f"Nova pergunta: {question[:100]}...")
        start_time = time.time()
        
        # 1. Retrieval: busca documentos relevantes
        logger.info(f"Buscando {top_k} documentos relevantes...")
        retrieved_docs = self._retrieve_documents(question, top_k=top_k)
        
        if not retrieved_docs:
            return {
                "answer": "Não encontrei documentos relevantes para responder sua pergunta. "
                          "Certifique-se de que os PDFs foram indexados corretamente.",
                "source_chunks": [],
                "model": self.llm_model,
                "elapsed_ms": int((time.time() - start_time) * 1000),
                "warning": "no_documents_found"
            }
        
        logger.info(f"  Recuperados {len(retrieved_docs)} documentos")
        
        # 2. Augmentation: monta prompt com contexto
        prompt = self._build_prompt(question, retrieved_docs)
        logger.info(f"  Prompt construído ({len(prompt)} caracteres)")
        
        # 3. Generation: gera resposta
        logger.info(f"  Gerando resposta com {self.llm_model}...")
        answer = self._generate_response(prompt)
        
        elapsed_ms = int((time.time() - start_time) * 1000)
        logger.info(f"✓ Resposta gerada em {elapsed_ms}ms")
        
        # 4. Retorna resultado completo
        return {
            "answer": answer,
            "source_chunks": retrieved_docs,
            "model": self.llm_model,
            "elapsed_ms": elapsed_ms,
            "top_k_used": len(retrieved_docs)
        }


def check_models_available() -> Dict[str, bool]:
    """
    Verifica se os modelos necessários estão instalados no Ollama.
    
    Returns:
        Dicionário com status de cada modelo
    """
    try:
        models_list = ollama.list()
        available_models = [model["name"] for model in models_list.get("models", [])]
        
        return {
            settings.embedding_model: any(
                settings.embedding_model in name for name in available_models
            ),
            settings.llm_model: any(
                settings.llm_model in name for name in available_models
            )
        }
    except Exception as e:
        logger.error(f"Erro ao listar modelos Ollama: {str(e)}")
        return {
            settings.embedding_model: False,
            settings.llm_model: False
        }


if __name__ == "__main__":
    # Para testes diretos
    chatbot = RAGChatbot()
    
    result = chatbot.chat(
        question="Como funciona o sistema de combate?",
        top_k=3
    )
    
    print("\n" + "=" * 60)
    print("RESPOSTA:")
    print("=" * 60)
    print(result["answer"])
    print("\n" + "=" * 60)
    print("FONTES:")
    print("=" * 60)
    for source in result["source_chunks"]:
        print(f"- {source['document']} (pág. {source['page']}, score: {source['score']})")
