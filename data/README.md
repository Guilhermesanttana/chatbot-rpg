# Exemplo de PDFs para testar o sistema

Esta pasta deve conter os arquivos PDF que você deseja indexar para o chatbot.

## Como usar

1. Adicione seus PDFs de RPG nesta pasta
2. Execute a ingestão via API: `POST /ingest`
3. Os PDFs serão processados e indexados automaticamente

## Tipos de PDFs recomendados

- Manuais básicos de RPG
- Livros de regras
- Suplementos de sistemas
- Guias de criação de personagens
- Manuais de combate
- Livros de cenário

## Nota

Esta pasta está vazia por padrão. Você precisa adicionar seus próprios PDFs antes de executar a ingestão.

Os PDFs devem:
- Estar em formato texto (não apenas imagens scaneadas)
- Não estar protegidos por senha
- Ter conteúdo extraível
