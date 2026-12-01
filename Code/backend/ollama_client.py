import httpx
import re
from typing import Dict, Any

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "qwen2.5-coder:3b"

async def refatorar_codigo_ollama(
    codigo: str,
    max_tokens: int = 1024
) -> Dict[str, Any]:
    """
    Envia código para o Ollama e retorna o código refatorado.
    """
    
    # Removemos as crases do prompt para evitar erros de formatação. 
    # Pedimos explicitamente ao modelo para devolver apenas o código, sem markdown.
    prompt = f"""És um especialista em refatoração de código Python.

TAREFA: Refatora o seguinte código seguindo estas boas práticas:

1. **Legibilidade**:
   - Usa nomes de variáveis descritivos em português ou inglês consistente
   - Segue PEP 8 (indentação 4 espaços, espaços após vírgulas)
   - Adiciona docstrings e comentários onde fizer sentido

2. **Robustez**:
   - Trata casos de erro e exceções (ex: divisão por zero, valores None)
   - Valida inputs quando necessário
   - Evita comportamentos inesperados

3. **Eficiência**:
   - Usa estruturas de dados e algoritmos apropriados
   - Evita código redundante

4. **Estrutura**:
   - Funções devem ser pequenas e focadas numa única responsabilidade
   - Evita variáveis globais (usa parâmetros e retornos)
   - Define todos os valores que utiliza (ex: condition deve ser passado como argumento)

**REGRAS IMPORTANTES**:
- Mantém exatamente a mesma funcionalidade do código original
- Não alteres o comportamento esperado da função
- Se o código tiver variáveis indefinidas, define-as como parâmetros da função
- Adiciona tipo de retorno (-> bool, -> int, etc.)

Aqui está o CÓDIGO ORIGINAL:
{codigo}

Responde APENAS com o código refatorado. NÃO uses blocos de markdown (como três crases). Devolve o código em texto puro.
"""
    
    payload = {
        "model": MODEL_NAME,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.2,
            "num_predict": max_tokens,
            "top_p": 0.9
        }
    }
    
    try:
        # Timeout de 5 minutos (300s) para o modelo ter tempo de carregar para a GPU
        async with httpx.AsyncClient(timeout=300.0) as client:
            response = await client.post(OLLAMA_URL, json=payload)
            response.raise_for_status()
            resultado = response.json()
            
            codigo_bruto = resultado.get("response", "")
            
            if not codigo_bruto.strip():
                return {
                    "success": False,
                    "error": "O modelo não devolveu nenhum código."
                }
            
            # O modelo pode ignorar a regra e usar crases na mesma. 
            # Vamos limpar a resposta por precaução.
            padrao = r"```(?:python)?\n?(.*?)```"
            match = re.search(padrao, codigo_bruto, re.DOTALL)
            
            if match:
                codigo_refatorado = match.group(1).strip()
            else:
                codigo_refatorado = codigo_bruto.strip()
            
            # Limpeza extra (remover crases soltas se existirem no inicio/fim)
            if codigo_refatorado.startswith("```"):
                codigo_refatorado = codigo_refatorado.split("\n", 1)[-1]
            if codigo_refatorado.endswith("```"):
                codigo_refatorado = codigo_refatorado.rsplit("\n", 1)[0]

            return {
                "success": True,
                "refactored_code": codigo_refatorado,
                "raw_response": codigo_bruto
            }
            
    except httpx.TimeoutException:
        return {
            "success": False,
            "error": "Tempo limite excedido (5 minutos). O modelo demorou demasiado a responder. Tenta novamente."
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Erro ao comunicar com o Ollama: {str(e)}"
        }
