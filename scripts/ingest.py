"""
Script auxiliar para testar a ingestão diretamente via linha de comando.
"""

import sys
import logging
from pathlib import Path

# Adiciona o diretório raiz ao path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.ingest import ingest_pdfs
from app.config import settings

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)


def main():
    """Executa a ingestão com opção de reset."""
    print("\n" + "=" * 60)
    print("SCRIPT DE INGESTÃO DE PDFs")
    print("=" * 60)
    print(f"Diretório de dados: {settings.get_data_path()}")
    print(f"Diretório Chroma: {settings.get_chroma_path()}")
    print("=" * 60)
    
    # Pergunta se quer fazer reset
    reset = input("\nDeseja limpar a coleção existente? (s/N): ").lower() == 's'
    
    try:
        result = ingest_pdfs(reset=reset)
        
        print("\n" + "=" * 60)
        print("✓ INGESTÃO CONCLUÍDA COM SUCESSO!")
        print("=" * 60)
        print(f"PDFs processados: {result['pdf_files']}")
        print(f"Total de páginas: {result['total_pages']}")
        print(f"Total de chunks: {result['total_chunks']}")
        print(f"Tempo total: {result['total_elapsed_seconds']:.2f}s")
        print("=" * 60)
        
    except Exception as e:
        print("\n" + "=" * 60)
        print("✗ ERRO NA INGESTÃO")
        print("=" * 60)
        print(f"Erro: {str(e)}")
        print("=" * 60)
        sys.exit(1)


if __name__ == "__main__":
    main()
