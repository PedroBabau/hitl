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

CÓDIGO ORIGINAL:
```python
{codigo}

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
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(OLLAMA_URL, json=payload)
            response.raise_for_status()
            resultado = response.json()
            
            codigo_bruto = resultado.get("response", "")
            
            # Extrair código dos marcadores
            padrao = r"```python\n(.*?)```"
            match = re.search(padrao, codigo_bruto, re.DOTALL)
            
            if match:
                codigo_refatorado = match.group(1).strip()
            else:
                # Fallback
                linhas = codigo_bruto.split("\n")
                codigo_limpo = []
                dentro_codigo = False
                
                for linha in linhas:
                    if "```python" in linha:
                        dentro_codigo = True
                        continue
                    if "```" in linha and dentro_codigo:
                        break
                    if dentro_codigo:
                        codigo_limpo.append(linha)
                
                codigo_refatorado = "\n".join(codigo_limpo).strip() if codigo_limpo else codigo_bruto
            
            return {
                "success": True,
                "refactored_code": codigo_refatorado,
                "raw_response": codigo_bruto
            }
            
    except httpx.TimeoutException:
        return {
            "success": False,
            "error": "Tempo limite excedido. O modelo demorou demasiado a responder."
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }