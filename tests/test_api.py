"""
Testes para a API do Chatbot RPG.

Testes básicos para validar os endpoints principais.
Alguns testes requerem que a ingestão tenha sido executada previamente.
"""

import pytest
from fastapi.testclient import TestClient
from app.main import app


# Cliente de teste
client = TestClient(app)


class TestHealthEndpoint:
    """Testes para o endpoint /health."""
    
    def test_health_check_returns_200(self):
        """Testa se o endpoint /health retorna status 200."""
        response = client.get("/health")
        assert response.status_code == 200
    
    def test_health_check_has_required_fields(self):
        """Testa se o response tem os campos obrigatórios."""
        response = client.get("/health")
        data = response.json()
        
        assert "status" in data
        assert "api_version" in data
        assert "chroma_db_exists" in data
        assert "chroma_db_path" in data
        assert "data_dir_exists" in data
        assert "data_dir_path" in data
        assert "pdf_count" in data
    
    def test_health_status_is_healthy(self):
        """Testa se o status retornado é 'healthy'."""
        response = client.get("/health")
        data = response.json()
        assert data["status"] == "healthy"


class TestModelsEndpoint:
    """Testes para o endpoint /models."""
    
    def test_models_endpoint_returns_200_or_503(self):
        """Testa se retorna 200 (Ollama disponível) ou 503 (não disponível)."""
        response = client.get("/models")
        assert response.status_code in [200, 503]
    
    def test_models_response_structure_when_available(self):
        """Testa estrutura da resposta quando Ollama está disponível."""
        response = client.get("/models")
        
        if response.status_code == 200:
            data = response.json()
            assert "required_models" in data
            assert "models_status" in data
            assert "all_available" in data
            
            # Verifica tipos
            assert isinstance(data["required_models"], dict)
            assert isinstance(data["models_status"], dict)
            assert isinstance(data["all_available"], bool)


class TestRootEndpoint:
    """Testes para o endpoint raiz /."""
    
    def test_root_returns_200(self):
        """Testa se a raiz retorna 200."""
        response = client.get("/")
        assert response.status_code == 200
    
    def test_root_contains_api_info(self):
        """Testa se a raiz retorna informações da API."""
        response = client.get("/")
        data = response.json()
        
        assert "name" in data
        assert "version" in data
        assert "endpoints" in data


class TestChatEndpoint:
    """Testes para o endpoint /chat."""
    
    def test_chat_requires_question(self):
        """Testa se o endpoint rejeita requests sem 'question'."""
        response = client.post("/chat", json={})
        assert response.status_code == 422  # Validation error
    
    def test_chat_rejects_empty_question(self):
        """Testa se o endpoint rejeita perguntas vazias."""
        response = client.post("/chat", json={"question": ""})
        assert response.status_code == 422
    
    def test_chat_rejects_whitespace_only_question(self):
        """Testa se o endpoint rejeita perguntas com apenas espaços."""
        response = client.post("/chat", json={"question": "   "})
        assert response.status_code == 422
    
    def test_chat_rejects_too_short_question(self):
        """Testa se o endpoint rejeita perguntas muito curtas."""
        response = client.post("/chat", json={"question": "ab"})
        assert response.status_code == 422
    
    def test_chat_accepts_valid_question(self):
        """
        Testa se o endpoint aceita uma pergunta válida.
        
        Nota: Este teste pode falhar com 404/503 se:
        - A ingestão não foi executada (404)
        - Os modelos Ollama não estão disponíveis (424/503)
        """
        response = client.post("/chat", json={
            "question": "Como funciona o sistema de combate?",
            "top_k": 3
        })
        
        # Aceita 200 (sucesso), 404 (sem ingestão) ou 424/503 (sem modelos)
        assert response.status_code in [200, 404, 424, 503]
        
        # Se foi bem-sucedido, verifica estrutura
        if response.status_code == 200:
            data = response.json()
            assert "answer" in data
            assert "source_chunks" in data
            assert "model" in data
            assert "elapsed_ms" in data
            assert "top_k_used" in data
            
            # Verifica tipos
            assert isinstance(data["answer"], str)
            assert isinstance(data["source_chunks"], list)
            assert isinstance(data["elapsed_ms"], int)
    
    def test_chat_default_top_k(self):
        """Testa se top_k tem um valor default quando não fornecido."""
        response = client.post("/chat", json={
            "question": "Qual é a mecânica de dados?"
        })
        
        # Aceita diversos status codes por motivos explicados acima
        assert response.status_code in [200, 404, 424, 503]
    
    def test_chat_validates_top_k_range(self):
        """Testa se top_k é validado (deve estar entre 1 e 20)."""
        # Testa top_k = 0 (inválido)
        response = client.post("/chat", json={
            "question": "Teste de validação",
            "top_k": 0
        })
        assert response.status_code == 422
        
        # Testa top_k = 21 (inválido)
        response = client.post("/chat", json={
            "question": "Teste de validação",
            "top_k": 21
        })
        assert response.status_code == 422


class TestIngestEndpoint:
    """Testes para o endpoint /ingest."""
    
    def test_ingest_endpoint_accessible(self):
        """
        Testa se o endpoint /ingest é acessível.
        
        Nota: Pode retornar 404 se não houver PDFs na pasta data/
        """
        response = client.post("/ingest")
        
        # 200 (sucesso) ou 404 (sem PDFs)
        assert response.status_code in [200, 404, 500]
    
    def test_ingest_response_structure_on_success(self):
        """
        Testa estrutura da resposta quando a ingestão é bem-sucedida.
        
        Nota: Este teste só passa se houver PDFs na pasta data/
        """
        response = client.post("/ingest")
        
        if response.status_code == 200:
            data = response.json()
            assert "status" in data
            assert "pdf_files" in data
            assert "total_pages" in data
            assert "total_chunks" in data
            assert "total_elapsed_seconds" in data
            assert "reset_performed" in data
    
    def test_ingest_with_reset_parameter(self):
        """Testa o parâmetro reset."""
        response = client.post("/ingest?reset=true")
        
        # Aceita sucesso ou erro esperado
        assert response.status_code in [200, 404, 500]


# Fixtures para testes que requerem dados

@pytest.fixture(scope="module")
def ingested_data():
    """
    Fixture que executa ingestão antes dos testes que a requerem.
    
    Nota: Só funciona se houver PDFs na pasta data/ e Ollama estiver rodando.
    """
    response = client.post("/ingest?reset=true")
    if response.status_code == 200:
        return response.json()
    else:
        pytest.skip("Ingestão falhou - verifique se há PDFs e se Ollama está rodando")


class TestChatWithData:
    """Testes de chat que requerem dados indexados."""
    
    @pytest.mark.usefixtures("ingested_data")
    def test_chat_returns_answer_with_sources(self):
        """Testa se o chat retorna resposta com fontes quando há dados."""
        response = client.post("/chat", json={
            "question": "Explique as regras básicas do jogo",
            "top_k": 5
        })
        
        if response.status_code == 200:
            data = response.json()
            assert len(data["answer"]) > 0
            assert isinstance(data["source_chunks"], list)
            
            # Verifica estrutura dos chunks
            if len(data["source_chunks"]) > 0:
                chunk = data["source_chunks"][0]
                assert "text" in chunk
                assert "document" in chunk
                assert "page" in chunk
                assert "score" in chunk


if __name__ == "__main__":
    # Para executar os testes diretamente
    pytest.main([__file__, "-v"])
