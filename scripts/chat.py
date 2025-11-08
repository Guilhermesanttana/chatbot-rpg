"""
Script auxiliar para testar o chat diretamente via linha de comando.
"""

import sys
import logging
from pathlib import Path

# Adiciona o diretório raiz ao path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.chat import RAGChatbot, check_models_available
from app.config import settings

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)


def print_sources(sources):
    """Imprime as fontes de forma formatada."""
    print("\n📚 FONTES CONSULTADAS:")
    print("-" * 60)
    for idx, source in enumerate(sources, 1):
        print(f"\n{idx}. {source['document']} (página {source['page']})")
        print(f"   Score: {source['score']:.4f}")
        print(f"   Trecho: {source['text'][:150]}...")


def main():
    """Interface de chat interativa."""
    print("\n" + "=" * 60)
    print("CHATBOT RPG - MODO INTERATIVO")
    print("=" * 60)
    
    # Verifica modelos
    print("\n🔍 Verificando modelos Ollama...")
    models_status = check_models_available()
    
    for model, available in models_status.items():
        status = "✓" if available else "✗"
        print(f"  {status} {model}: {'disponível' if available else 'NÃO DISPONÍVEL'}")
    
    if not all(models_status.values()):
        print("\n⚠ AVISO: Alguns modelos não estão disponíveis!")
        print("Execute: ollama pull <nome-do-modelo>")
        sys.exit(1)
    
    # Inicializa chatbot
    print("\n🤖 Inicializando chatbot...")
    try:
        chatbot = RAGChatbot()
        print("✓ Chatbot pronto!\n")
    except Exception as e:
        print(f"✗ Erro ao inicializar chatbot: {str(e)}")
        sys.exit(1)
    
    print("=" * 60)
    print("Digite suas perguntas (ou 'sair' para encerrar)")
    print("=" * 60)
    
    # Loop de chat
    while True:
        try:
            question = input("\n❓ Você: ").strip()
            
            if not question:
                continue
            
            if question.lower() in ['sair', 'exit', 'quit']:
                print("\n👋 Até logo!")
                break
            
            # Processa pergunta
            print("\n🤔 Processando...")
            result = chatbot.chat(question=question, top_k=5)
            
            # Exibe resposta
            print("\n" + "=" * 60)
            print("💬 RESPOSTA:")
            print("=" * 60)
            print(result['answer'])
            
            # Exibe fontes
            if result['source_chunks']:
                print_sources(result['source_chunks'])
            
            # Exibe metadados
            print("\n" + "-" * 60)
            print(f"⚙️  Modelo: {result['model']} | "
                  f"Tempo: {result['elapsed_ms']}ms | "
                  f"Fontes: {result['top_k_used']}")
            print("=" * 60)
            
        except KeyboardInterrupt:
            print("\n\n👋 Até logo!")
            break
        
        except Exception as e:
            print(f"\n✗ Erro: {str(e)}")


if __name__ == "__main__":
    main()
