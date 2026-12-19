#!/usr/bin/env python3
"""
Teste da API de FIIs para o cronjob CVM.
"""

import os
import json
import requests
from datetime import datetime

# Carrega configurações do .env
try:
    from dotenv import load_dotenv
    load_dotenv('.env.local')
except ImportError:
    pass

MAIN_SERVER_URL = os.getenv('MAIN_SERVER_URL', 'http://localhost:8000')
API_TOKEN = os.getenv('API_TOKEN', 'your-secret-token')
CRON_HMAC_SECRET = os.getenv('CRON_HMAC_SECRET')
CRON_HMAC_DEBUG = os.getenv('CRON_HMAC_DEBUG', 'false').lower() == 'true'

def generate_hmac_signature(data: str, secret: str) -> str:
    """Gera assinatura HMAC para autenticação."""
    import hmac
    import hashlib
    import base64
    
    if not secret:
        return ""
    
    # Se o secret está em base64, decodifica
    try:
        secret_bytes = base64.b64decode(secret)
    except:
        secret_bytes = secret.encode('utf-8')
    
    signature = hmac.new(
        secret_bytes,
        data.encode('utf-8'),
        hashlib.sha256
    ).digest()
    
    return base64.b64encode(signature).decode('utf-8')

def make_authenticated_request(method: str, url: str, data=None):
    """Faz requisição autenticada com HMAC (se configurado) ou apenas Bearer token."""
    import time, uuid, hashlib, hmac, base64
    from urllib.parse import urlparse
    
    headers = {
        'Content-Type': 'application/json',
        'X-Forwarded-Proto': 'https',
    }
    
    # Se não tem HMAC configurado, usa apenas Bearer token (como anbima_cronjob)
    if not CRON_HMAC_SECRET:
        if API_TOKEN and API_TOKEN != 'your-secret-token':
            headers['Authorization'] = f'Bearer {API_TOKEN}'
            print("🔑 Usando autenticação Bearer token (sem HMAC)")
        else:
            print("⚠️  Sem autenticação (sem HMAC nem API_TOKEN)")
    else:
        # Usa HMAC + Bearer token
        try:
            secret_bytes = base64.b64decode(CRON_HMAC_SECRET, validate=True)
        except Exception:
            secret_bytes = CRON_HMAC_SECRET.encode('utf-8')
        
        timestamp = str(int(time.time()))
        nonce = str(uuid.uuid4())
        
        # Prepara body para hash
        body_bytes = b''
        body_str = ''
        if data is not None:
            body_str = json.dumps(data, separators=(',', ':'), ensure_ascii=False)
            body_bytes = body_str.encode('utf-8')
        
        body_hash = hashlib.sha256(body_bytes).hexdigest()
        
        # Normaliza path (somente path, sem host/query)
        parsed = urlparse(url)
        sign_path = parsed.path if parsed.path else url
        
        # String para assinar (seguindo padrão do sistema)
        to_sign = f"{method}|{sign_path}|{body_hash}|{timestamp}|{nonce}".encode('utf-8')
        signature = base64.b64encode(hmac.new(secret_bytes, to_sign, hashlib.sha256).digest()).decode('ascii')
        
        headers.update({
            'Authorization': f'Bearer {API_TOKEN}',
            'X-Timestamp': timestamp,
            'X-Nonce': nonce,
            'X-Signature': signature
        })
        
        if CRON_HMAC_DEBUG:
            print(f"🔐 HMAC Debug:")
            print(f"   Method: {method}")
            print(f"   Path: {sign_path}")
            print(f"   Body Hash: {body_hash}")
            print(f"   Timestamp: {timestamp}")
            print(f"   Nonce: {nonce}")
            print(f"   Signature: {signature[:24]}...")
    
    if method.upper() == 'GET':
        response = requests.get(url, headers=headers, timeout=30, allow_redirects=False)
    elif method.upper() == 'POST':
        body_payload = None
        if data is not None:
            if not body_bytes:
                body_payload = json.dumps(data, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
            else:
                body_payload = body_bytes
        response = requests.post(
            url,
            headers=headers,
            data=body_payload,
            timeout=30,
            allow_redirects=False
        )
    else:
        raise ValueError(f"Método HTTP não suportado: {method}")
    
    if response.status_code in (301, 302, 307, 308):
        print(f"⚠️ Redirect {response.status_code} para {response.headers.get('Location')}")
    return response

def test_get_cnpjs():
    """Testa o endpoint GET /api/fii-cnpjs/"""
    print("\n📋 Testando GET /api/fii-cnpjs/...")
    
    try:
        url = f"{MAIN_SERVER_URL}/data_provider/api/fii-cnpjs/"
        response = make_authenticated_request('GET', url)
        
        print(f"   Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"   CNPJs encontrados: {data.get('total_count', 0)}")
            print(f"   Timestamp: {data.get('timestamp', 'N/A')}")
            
            # Mostra alguns CNPJs como exemplo
            cnpjs = data.get('cnpjs', [])
            if cnpjs:
                print(f"   Exemplos: {cnpjs[:3]}")
        else:
            print(f"   Erro: {response.text}")
            
    except Exception as e:
        print(f"   ❌ Erro: {e}")

def test_post_fii_data():
    """Testa o endpoint POST /api/fii-data/"""
    print("\n📤 Testando POST /api/fii-data/...")
    
    # Dados de teste simulando métricas completas de um FII
    test_data = {
        "fiis": [
            {
                "CNPJ_Fundo_Classe": "12.345.678/0001-90",
                "CNPJ_Normalized": "12345678000190",
                "Nome_Fundo_Classe": "FUNDO IMOBILIÁRIO TESTE",
                "Data_Referencia": "2025-01-31",
                "Data_Entrega": "2025-02-15",
                "Quantidade_Cotas_Emitidas": "1000000",
                "Valor_Ativo": "15100000.00",
                "Patrimonio_Liquido": "15000000.50",
                "Cotas_Emitidas": "1000000",
                "Valor_Patrimonial_Cotas": "15.00",
                "Percentual_Despesas_Taxa_Administracao": "0.012",
                "Percentual_Rentabilidade_Efetiva_Mes": "0.015",
                "Percentual_Rentabilidade_Patrimonial_Mes": "0.013",
                "Percentual_Dividend_Yield_Mes": "0.007",
                "Percentual_Amortizacao_Cotas_Mes": "0.0",
                "Data_Informacao_Numero_Cotistas": "2025-01-31",
                "Total_Numero_Cotistas": "150",
                "Tipo_Fundo_Classe": "FII",
                "Segmento_Atuacao": "SHOPPING CENTERS",
                "Nome_Administrador": "ADMINISTRADORA TESTE LTDA",
                "CNPJ_Administrador": "98.765.432/0001-10",
                "Site": "https://www.teste.com.br",
                "Email": "contato@teste.com.br",
                "Telefone1": "(11) 1234-5678",
                "Logradouro": "Rua Teste, 123",
                "Complemento": "Sala 456",
                "Bairro": "Centro",
                "Cidade": "São Paulo",
                "Estado": "SP",
                "CEP": "01234-567",
                "Publico_Alvo": "Investidores Qualificados",
                "Tipo_Gestao": "Ativa",
                "Mandato": "Indeterminado",
                "Data_Funcionamento": "2020-01-15",
                "Prazo_Duracao": "Indeterminado",
                "Data_Prazo_Duracao": None,
                "Encerramento_Exercicio_Social": "31/12",
                "Codigo_ISIN": "BRFIITEST123456",
                "Fundo_Exclusivo": "N",
                "Cotistas_Vinculo_Familiar": "N",
                "Mercado_Negociacao_Bolsa": "S",
                "Mercado_Negociacao_MB": "N",
                "Mercado_Negociacao_MBO": "N",
                "Entidade_Administradora_BVMF": "S",
                "Entidade_Administradora_CETIP": "N",
                "Versao": "1"
            }
        ],
        "total_count": 1,
        "processed_at": datetime.now().isoformat()
    }
    
    try:
        url = f"{MAIN_SERVER_URL}/data_provider/api/fii-data/"
        response = make_authenticated_request('POST', url, test_data)
        
        print(f"   Status: {response.status_code}")
        
        if response.status_code == 201:
            data = response.json()
            print(f"   ✅ Sucesso!")
            print(f"   Processados: {data.get('processed', 0)}")
            print(f"   Criados: {data.get('created', 0)}")
            print(f"   Atualizados: {data.get('updated', 0)}")
            print(f"   Total: {data.get('total', 0)}")
            print(f"   Mensagem: {data.get('message', 'N/A')}")
            
            errors = data.get('errors', [])
            if errors:
                print(f"   Erros: {errors}")
        else:
            print(f"   ❌ Erro: {response.text}")
            
    except Exception as e:
        print(f"   ❌ Erro: {e}")

def test_api_health():
    """Testa se a API está respondendo."""
    print("\n🏥 Testando saúde da API...")
    
    try:
        # Testa endpoint de CNPJs (mais simples)
        url = f"{MAIN_SERVER_URL}/data_provider/api/fii-cnpjs/"
        response = requests.get(url, timeout=10)
        
        print(f"   Status: {response.status_code}")
        
        if response.status_code in [200, 401, 403]:  # 401/403 são esperados sem auth
            print("   ✅ API está respondendo")
        else:
            print("   ⚠️  API pode estar com problemas")
            
    except Exception as e:
        print(f"   ❌ API não está respondendo: {e}")

def main():
    """Executa todos os testes."""
    print("🧪 Testando API de FIIs para cronjob CVM")
    print(f"   Servidor: {MAIN_SERVER_URL}")
    print(f"   Token configurado: {'✅' if API_TOKEN != 'your-secret-token' else '❌'}")
    print(f"   HMAC configurado: {'✅' if CRON_HMAC_SECRET else '❌'}")
    
    # Testa saúde da API primeiro
    test_api_health()
    
    # Testa endpoints autenticados
    test_get_cnpjs()
    test_post_fii_data()
    
    print("\n🎉 Testes concluídos!")

if __name__ == "__main__":
    main()
