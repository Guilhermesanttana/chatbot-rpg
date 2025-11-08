# Guia Rápido de Início

## Passos para começar em 5 minutos

### 1. Configuração inicial

```powershell
# 1. Criar e ativar ambiente virtual
python -m venv venv
.\venv\Scripts\Activate.ps1

# 2. Instalar dependências
pip install --upgrade pip
pip install -r requirements.txt

# 3. Copiar arquivo de configuração
copy .env.example .env
```

### 2. Instalar Ollama e modelos

```powershell
# Baixe o Ollama em: https://ollama.com/download/windows
# Após instalação, baixe os modelos:

ollama pull nomic-embed-text
ollama pull llama3

# Verifique se está rodando:
ollama list
```

### 3. Adicionar PDFs

Coloque seus PDFs de RPG na pasta `data/`

### 4. Iniciar a API

```powershell
uvicorn app.main:app --reload
```

A API estará em: http://localhost:8000

### 5. Indexar documentos

```powershell
# Em outro terminal:
curl -X POST "http://localhost:8000/ingest"
```

### 6. Fazer perguntas

```powershell
curl -X POST "http://localhost:8000/chat" -H "Content-Type: application/json" -d "{\"question\": \"Como funciona o combate?\", \"top_k\": 5}"
```

## Ou use os scripts auxiliares

```powershell
# Ingestão interativa
python scripts/ingest.py

# Chat interativo no terminal
python scripts/chat.py
```

## Documentação completa

Acesse a documentação interativa da API em:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## Endpoints principais

- `GET /health` - Status da API
- `POST /ingest` - Indexar PDFs
- `POST /chat` - Fazer perguntas
- `GET /models` - Verificar modelos Ollama

## Problemas comuns

### "Import could not be resolved"
→ Ative o ambiente virtual: `.\venv\Scripts\Activate.ps1`

### "Modelo não disponível"
→ Execute: `ollama pull nomic-embed-text` e `ollama pull llama3`

### "Coleção não encontrada"
→ Execute a ingestão primeiro: `POST /ingest`

### "Nenhum PDF encontrado"
→ Adicione PDFs na pasta `data/`

## Mais informações

Consulte o `README.md` completo para detalhes sobre:
- Configurações avançadas
- Troubleshooting detalhado
- Docker
- Testes automatizados
- Arquitetura do sistema
