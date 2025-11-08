# Chatbot RPG API - RAG com Ollama e Chroma

Sistema completo de chatbot especializado em RPG usando **Retrieval-Augmented Generation (RAG)** com FastAPI, Ollama e Chroma.

O chatbot responde perguntas baseadas exclusivamente no conteúdo de PDFs locais do projeto, permitindo consultas inteligentes sobre regras, mecânicas e sistemas de RPG.

---

## 🎯 Características

- ✅ **API REST completa** com FastAPI
- ✅ **RAG Pipeline**: Retrieval + Generation usando Ollama local
- ✅ **Vector Store persistente** com Chroma (SQLite local)
- ✅ **Processamento de PDFs** com extração robusta de texto
- ✅ **Embeddings e LLM locais** via Ollama (sem custos de API)
- ✅ **Chunks com overlap** para melhor contexto
- ✅ **Sources com scores** de similaridade
- ✅ **Validação de entrada** e tratamento de erros
- ✅ **Logging detalhado** para debug
- ✅ **Testes automatizados** com pytest

---

## 📋 Requisitos

### Sistema
- **Python 3.11** (recomendado 3.11.x)
- **Ollama** instalado e rodando localmente
- **Windows/Linux/macOS**

### Modelos Ollama Necessários
Você precisa baixar estes modelos antes de usar a API:

```bash
ollama pull nomic-embed-text  # Modelo de embeddings (~274 MB)
ollama pull llama3            # Modelo de geração (~4.7 GB)
```

> **Alternativas de LLM**: Você pode usar outros modelos como `deepseek-r1`, `mistral`, `phi3`, etc. Basta alterar no arquivo `.env`.

---

## 🚀 Instalação e Configuração

### 1. Clone ou baixe o projeto

```bash
cd c:\dev\chatbot-rpg
```

### 2. Crie e ative um ambiente virtual

**No Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**No Windows (CMD):**
```cmd
python -m venv venv
venv\Scripts\activate.bat
```

**No Linux/macOS:**
```bash
python3.11 -m venv venv
source venv/bin/activate
```

### 3. Instale as dependências

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure as variáveis de ambiente

Copie o arquivo de exemplo e ajuste conforme necessário:

```bash
copy .env.example .env  # Windows
# ou
cp .env.example .env    # Linux/macOS
```

**Conteúdo do `.env`** (valores padrão já funcionam):
```env
OLLAMA_BASE_URL=http://localhost:11434
EMBEDDING_MODEL=nomic-embed-text
LLM_MODEL=llama3
CHROMA_PERSIST_DIR=./chroma_db
COLLECTION_NAME=rpg_documents
DATA_DIR=./data
CHUNK_SIZE=1000
CHUNK_OVERLAP=200
DEFAULT_TOP_K=5
```

### 5. Instale e inicie o Ollama

#### Windows
1. Baixe o instalador: [https://ollama.com/download/windows](https://ollama.com/download/windows)
2. Execute o instalador
3. Ollama inicia automaticamente como serviço

#### Linux
```bash
curl -fsSL https://ollama.com/install.sh | sh
```

#### macOS
```bash
brew install ollama
```

**Verifique se Ollama está rodando:**
```bash
ollama list  # Deve listar os modelos instalados
```

### 6. Baixe os modelos necessários

```bash
ollama pull nomic-embed-text
ollama pull llama3
```

**Aguarde o download** (pode demorar alguns minutos dependendo da conexão).

### 7. Adicione seus PDFs

Coloque os arquivos PDF de RPG na pasta `data/`:

```
chatbot-rpg/
├── data/
│   ├── manual-basico-rpg.pdf
│   ├── regras-combate.pdf
│   ├── criacao-personagens.pdf
│   └── ...
```

> **Importante**: Sem PDFs, a API não conseguirá indexar documentos.

---

## 🎮 Uso da API

### Inicie o servidor

```bash
uvicorn app.main:app --reload
```

A API estará disponível em: **http://localhost:8000**

### Documentação Interativa

Acesse a documentação Swagger em: **http://localhost:8000/docs**

---

## 📡 Endpoints da API

### 1. `GET /health` - Status da API

Verifica se a API está funcionando e se o Chroma DB foi criado.

**Request:**
```bash
curl http://localhost:8000/health
```

**Response:**
```json
{
  "status": "healthy",
  "api_version": "1.0.0",
  "chroma_db_exists": true,
  "chroma_db_path": "c:\\dev\\chatbot-rpg\\chroma_db",
  "data_dir_exists": true,
  "data_dir_path": "c:\\dev\\chatbot-rpg\\data",
  "pdf_count": 3
}
```

---

### 2. `POST /ingest` - Indexa PDFs

Carrega todos os PDFs da pasta `data/`, extrai texto, divide em chunks e indexa no Chroma.

**Request:**
```bash
curl -X POST "http://localhost:8000/ingest?reset=false"
```

**Parâmetros:**
- `reset` (opcional): Se `true`, remove a coleção existente antes de indexar

**Response:**
```json
{
  "status": "success",
  "pdf_files": 3,
  "total_pages": 245,
  "total_chunks": 892,
  "index_stats": {
    "status": "success",
    "chunks_indexed": 892,
    "collection_name": "rpg_documents",
    "elapsed_seconds": 124.56,
    "embedding_model": "nomic-embed-text"
  },
  "total_elapsed_seconds": 128.34,
  "reset_performed": false
}
```

**Possíveis Erros:**
- `404`: Nenhum PDF encontrado em `data/`
- `500`: Erro ao processar PDFs ou modelo não disponível

---

### 3. `POST /chat` - Pergunta ao Chatbot

Envia uma pergunta e recebe resposta gerada com base nos documentos indexados.

**Request:**
```bash
curl -X POST "http://localhost:8000/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Como funciona o sistema de combate?",
    "top_k": 5
  }'
```

**Body JSON:**
```json
{
  "question": "Como funciona o sistema de combate?",
  "top_k": 5
}
```

**Parâmetros:**
- `question` (obrigatório): Pergunta do usuário (3-1000 caracteres)
- `top_k` (opcional): Número de documentos a recuperar (1-20, padrão: 5)

**Response:**
```json
{
  "answer": "O sistema de combate funciona através de rodadas, onde cada personagem tem uma ação principal e uma ação bônus. O ataque é resolvido com 1d20 + modificadores contra a Classe de Armadura (CA) do alvo. Se o resultado for maior ou igual à CA, o ataque acerta e causa dano conforme a arma usada.",
  "source_chunks": [
    {
      "text": "Combate é dividido em rodadas de 6 segundos...",
      "document": "manual-basico-rpg.pdf",
      "page": 45,
      "chunk_index": 0,
      "score": 0.8732,
      "distance": 0.1453
    },
    {
      "text": "Para realizar um ataque, role 1d20 e adicione...",
      "document": "regras-combate.pdf",
      "page": 12,
      "chunk_index": 2,
      "score": 0.8521,
      "distance": 0.1734
    }
  ],
  "model": "llama3",
  "elapsed_ms": 3421,
  "top_k_used": 5
}
```

**Possíveis Erros:**
- `400`: Pergunta inválida (vazia, muito curta)
- `404`: Documentos não foram indexados (execute `/ingest` primeiro)
- `424`: Modelo Ollama não disponível
- `503`: Chatbot não disponível

---

### 4. `GET /models` - Status dos Modelos Ollama

Verifica se os modelos necessários estão instalados no Ollama.

**Request:**
```bash
curl http://localhost:8000/models
```

**Response:**
```json
{
  "required_models": {
    "embedding": "nomic-embed-text",
    "llm": "llama3"
  },
  "models_status": {
    "nomic-embed-text": true,
    "llama3": true
  },
  "all_available": true
}
```

**Possíveis Erros:**
- `503`: Não foi possível conectar ao Ollama

---

## 🧪 Executando os Testes

### Executar todos os testes

```bash
pytest tests/ -v
```

### Executar testes com cobertura

```bash
pytest tests/ --cov=app --cov-report=html
```

A cobertura será gerada em `htmlcov/index.html`.

### Testes específicos

```bash
pytest tests/test_api.py::TestHealthEndpoint -v
pytest tests/test_api.py::TestChatEndpoint::test_chat_accepts_valid_question -v
```

**Nota**: Alguns testes requerem que:
1. Ollama esteja rodando
2. Os modelos estejam baixados
3. Haja PDFs na pasta `data/` e ingestão tenha sido executada

---

## 📁 Estrutura do Projeto

```
chatbot-rpg/
├── app/
│   ├── __init__.py          # Inicialização do módulo
│   ├── config.py            # Configurações e variáveis de ambiente
│   ├── ingest.py            # Carregamento e indexação de PDFs
│   ├── chat.py              # Pipeline RAG (retrieval + generation)
│   └── main.py              # FastAPI app e rotas
├── data/                    # PDFs a serem indexados
├── chroma_db/               # Vector store persistente (gerado automaticamente)
├── tests/
│   ├── __init__.py
│   └── test_api.py          # Testes automatizados
├── venv/                    # Ambiente virtual (não commitado)
├── .env                     # Variáveis de ambiente (não commitado)
├── .env.example             # Template de variáveis
├── .gitignore               # Arquivos ignorados pelo Git
├── requirements.txt         # Dependências Python
├── Dockerfile               # Container Docker (opcional)
└── README.md                # Este arquivo
```

---

## 🐛 Troubleshooting

### Erro: "Import could not be resolved"

**Causa**: Dependências não instaladas ou ambiente virtual não ativado.

**Solução**:
```bash
# Ative o ambiente virtual
.\venv\Scripts\Activate.ps1  # Windows PowerShell
# ou
source venv/bin/activate     # Linux/macOS

# Reinstale as dependências
pip install -r requirements.txt
```

---

### Erro: "Não foi possível gerar embedding"

**Causa**: Modelo de embeddings não está instalado no Ollama.

**Solução**:
```bash
ollama pull nomic-embed-text
```

---

### Erro: "Coleção 'rpg_documents' não encontrada"

**Causa**: Ingestão não foi executada.

**Solução**:
```bash
# Via API
curl -X POST "http://localhost:8000/ingest"

# Ou via código
python -c "from app.ingest import ingest_pdfs; ingest_pdfs(reset=True)"
```

---

### Erro: "Nenhum PDF encontrado"

**Causa**: Pasta `data/` está vazia.

**Solução**: Adicione PDFs na pasta `data/`.

---

### Erro: "Connection refused" ao acessar Ollama

**Causa**: Ollama não está rodando.

**Solução**:
```bash
# Verifique se está rodando
ollama list

# No Windows, Ollama deve iniciar automaticamente
# No Linux/macOS, inicie manualmente se necessário
ollama serve
```

---

### Performance lenta na geração de respostas

**Causa**: Modelos LLM grandes rodam lentamente sem GPU.

**Soluções**:
- Use modelos menores: `ollama pull phi3` (3.8 GB) ou `ollama pull mistral` (4.1 GB)
- Ajuste `top_k` para valores menores (3 em vez de 5)
- Use GPU compatível com Ollama

---

### Erro ao extrair texto de PDF

**Causa**: PDF pode estar corrompido, protegido por senha ou ser imagem scaneada.

**Solução**:
- Verifique se o PDF abre normalmente
- Remova proteção de senha se houver
- Para PDFs scaneados, use ferramentas de OCR antes da ingestão

---

## 🔧 Configuração Avançada

### Alterar modelo LLM

Edite `.env`:
```env
LLM_MODEL=mistral  # ou deepseek-r1, phi3, etc
```

Depois baixe o modelo:
```bash
ollama pull mistral
```

### Alterar tamanho dos chunks

Edite `.env`:
```env
CHUNK_SIZE=800     # Chunks menores
CHUNK_OVERLAP=150  # Menos overlap
```

Depois re-indexe:
```bash
curl -X POST "http://localhost:8000/ingest?reset=true"
```

### Usar outro diretório para PDFs

Edite `.env`:
```env
DATA_DIR=C:\meus-rpgs\pdfs
```

---

## 🐳 Docker (Opcional)

### Construir a imagem

```bash
docker build -t chatbot-rpg .
```

### Executar o container

```bash
docker run -d \
  -p 8000:8000 \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/chroma_db:/app/chroma_db \
  --name chatbot-rpg \
  chatbot-rpg
```

**Nota**: Ollama deve estar acessível do container. Use `host.docker.internal` no `.env`:
```env
OLLAMA_BASE_URL=http://host.docker.internal:11434
```

---

## 📝 Exemplo de Uso Completo

### 1. Iniciar tudo do zero

```bash
# 1. Ativar ambiente virtual
.\venv\Scripts\Activate.ps1

# 2. Instalar dependências
pip install -r requirements.txt

# 3. Verificar Ollama
ollama list

# 4. Baixar modelos se necessário
ollama pull nomic-embed-text
ollama pull llama3

# 5. Adicionar PDFs na pasta data/
# (copie seus arquivos manualmente)

# 6. Iniciar API
uvicorn app.main:app --reload
```

### 2. Em outro terminal, fazer ingestão

```bash
curl -X POST "http://localhost:8000/ingest?reset=true"
```

### 3. Fazer perguntas

```bash
curl -X POST "http://localhost:8000/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Quais são as classes disponíveis?",
    "top_k": 5
  }'
```

---

## 🤝 Contribuindo

Contribuições são bem-vindas! Por favor:

1. Fork o projeto
2. Crie uma branch para sua feature (`git checkout -b feature/nova-funcionalidade`)
3. Commit suas mudanças (`git commit -m 'Adiciona nova funcionalidade'`)
4. Push para a branch (`git push origin feature/nova-funcionalidade`)
5. Abra um Pull Request

---

## 📄 Licença

Este projeto é fornecido "como está" para fins educacionais e de demonstração.

---

## 🙏 Agradecimentos

- [FastAPI](https://fastapi.tiangolo.com/) - Framework web moderno
- [Ollama](https://ollama.com/) - LLMs locais simplificados
- [Chroma](https://www.trychroma.com/) - Vector database open-source
- [LangChain](https://www.langchain.com/) - Framework para LLM apps

---

**Desenvolvido com ❤️ para a comunidade de RPG**
