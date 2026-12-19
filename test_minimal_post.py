#!/usr/bin/env python3
"""
Teste específico para POST /api/fii-data/ com payload mínimo.
"""

import os
import requests
import json
import hmac
import hashlib
import base64
import time
import uuid
from urllib.parse import urlparse

# Carrega configurações do .env
try:
    from dotenv import load_dotenv
    load_dotenv('.env.local')
except ImportError:
    pass

MAIN_SERVER_URL = os.getenv('MAIN_SERVER_URL', 'http://localhost:8000')
API_TOKEN = os.getenv('API_TOKEN', 'your-secret-token')
CRON_HMAC_SECRET = os.getenv('CRON_HMAC_SECRET', 'local-dev-secret-please-change')
CRON_HMAC_DEBUG = os.getenv('CRON_HMAC_DEBUG', 'false').lower() == 'true'

def make_authenticated_request(method: str, url: str, data=None):
    """Faz requisição autenticada com HMAC."""
    headers = {
        'Content-Type': 'application/json'
    }
    
    # Se não tem HMAC configurado, usa apenas Bearer token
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
        if data:
            body_bytes = json.dumps(data, sort_keys=True).encode('utf-8')
        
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
            print(f"   Signature: {signature}")
            print(f"   Signature completa: {signature}")
    
    if method.upper() == 'GET':
        response = requests.get(url, headers=headers, timeout=30)
    elif method.upper() == 'POST':
        response = requests.post(url, headers=headers, json=data, timeout=30)
    else:
        raise ValueError(f"Método HTTP não suportado: {method}")
    
    return response

def test_minimal_post():
    """Testa POST com payload mínimo."""
    print("🧪 Testando POST /api/fii-data/ com payload mínimo...")
    
    # Payload mínimo com apenas 1 FII
    minimal_payload = {
        'fiis': [
            {
                'CNPJ_Fundo_Classe': '12.345.678/0001-90',
                'CNPJ_Normalized': '12345678000190',
                'Nome_Fundo_Classe': 'FUNDO IMOBILIÁRIO TESTE',
                'Data_Referencia': '2025-01-31',
                'Data_Entrega': '2025-02-15',
                'Quantidade_Cotas_Emitidas': '1000000',
                'VL_PATRIM_LIQ': '15000000.50',
                'VL_QUOTA': '15.00',
                'NR_COTST': '150',
                'Tipo_Fundo_Classe': 'FII',
                'Segmento_Atuacao': 'SHOPPING CENTERS',
                'Nome_Administrador': 'ADMINISTRADORA TESTE LTDA',
                'CNPJ_Administrador': '98.765.432/0001-10',
                'Site': 'https://www.teste.com.br',
                'Email': 'contato@teste.com.br',
                'Telefone1': '(11) 1234-5678',
                'Logradouro': 'Rua Teste, 123',
                'Complemento': 'Sala 456',
                'Bairro': 'Centro',
                'Cidade': 'São Paulo',
                'Estado': 'SP',
                'CEP': '01234-567',
                'Publico_Alvo': 'Investidores Qualificados',
                'Tipo_Gestao': 'Ativa',
                'Mandato': 'Indeterminado',
                'Data_Funcionamento': '2020-01-15',
                'Prazo_Duracao': 'Indeterminado',
                'Data_Prazo_Duracao': None,
                'Encerramento_Exercicio_Social': '31/12',
                'Codigo_ISIN': 'BRFIITEST123456',
                'Fundo_Exclusivo': 'N',
                'Cotistas_Vinculo_Familiar': 'N',
                'Mercado_Negociacao_Bolsa': 'S',
                'Mercado_Negociacao_MB': 'N',
                'Mercado_Negociacao_MBO': 'N',
                'Entidade_Administradora_BVMF': 'S',
                'Entidade_Administradora_CETIP': 'N',
                'Versao': '1'
            }
        ],
        'total_count': 1,
        'processed_at': '2025-01-15T10:30:00'
    }
    
    url = f"{MAIN_SERVER_URL}/data_provider/api/fii-data/"
    
    try:
        response = make_authenticated_request('POST', url, minimal_payload)
        print(f"   Status: {response.status_code}")
        
        if response.status_code == 201:
            print("   ✅ Sucesso! POST funcionando")
        else:
            print(f"   ❌ Erro: {response.text}")
            
    except Exception as e:
        print(f"   ❌ Erro na requisição: {e}")

def main():
    """Executa teste de POST mínimo."""
    print("🧪 Teste de POST Mínimo")
    print(f"   Servidor: {MAIN_SERVER_URL}")
    print(f"   Token: {API_TOKEN[:10]}...")
    print(f"   HMAC Secret: {CRON_HMAC_SECRET[:10]}...")
    
    test_minimal_post()

if __name__ == "__main__":
    main()
