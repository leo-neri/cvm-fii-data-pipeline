#!/usr/bin/env python3
"""
Teste simples para verificar se o HMAC está funcionando.
"""

import os
import requests
import json
import hmac
import hashlib
import base64
import time
import uuid
from datetime import datetime

# Carrega configurações do .env
try:
    from dotenv import load_dotenv
    load_dotenv('.env.local')
except ImportError:
    pass

MAIN_SERVER_URL = os.getenv('MAIN_SERVER_URL', 'http://localhost:8000')
API_TOKEN = os.getenv('API_TOKEN', 'your-secret-token')
CRON_HMAC_SECRET = os.getenv('CRON_HMAC_SECRET', 'local-dev-secret-please-change')

def generate_hmac_signature(method: str, path: str, body: str, timestamp: str, nonce: str) -> str:
    """Gera assinatura HMAC seguindo o padrão do sistema."""
    # Converte body para SHA256
    body_sha256 = hashlib.sha256(body.encode('utf-8')).hexdigest()
    
    # String para assinar
    string_to_sign = f"{method}|{path}|{body_sha256}|{timestamp}|{nonce}"
    
    # Gera HMAC
    signature = hmac.new(
        CRON_HMAC_SECRET.encode('utf-8'),
        string_to_sign.encode('utf-8'),
        hashlib.sha256
    ).digest()
    
    return base64.b64encode(signature).decode('ascii')

def test_hmac_auth():
    """Testa autenticação HMAC."""
    print("🔐 Testando autenticação HMAC...")
    
    # Dados para o teste
    method = "GET"
    path = "/data_provider/api/fii-cnpjs/"
    body = ""
    timestamp = str(int(time.time()))
    nonce = str(uuid.uuid4())
    
    # Gera assinatura
    signature = generate_hmac_signature(method, path, body, timestamp, nonce)
    
    print(f"   Method: {method}")
    print(f"   Path: {path}")
    print(f"   Timestamp: {timestamp}")
    print(f"   Nonce: {nonce}")
    print(f"   Signature: {signature[:20]}...")
    
    # Headers
    headers = {
        'Authorization': f'Bearer {API_TOKEN}',
        'Content-Type': 'application/json',
        'X-Timestamp': timestamp,
        'X-Nonce': nonce,
        'X-Signature': signature
    }
    
    # Faz requisição
    url = f"{MAIN_SERVER_URL}{path}"
    print(f"   URL: {url}")
    
    try:
        response = requests.get(url, headers=headers, timeout=10)
        print(f"   Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"   ✅ Sucesso! CNPJs encontrados: {data.get('total_count', 0)}")
        else:
            print(f"   ❌ Erro: {response.text}")
            
    except Exception as e:
        print(f"   ❌ Erro na requisição: {e}")

def test_simple_auth():
    """Testa apenas com Bearer token (sem HMAC)."""
    print("\n🔑 Testando apenas Bearer token...")
    
    headers = {
        'Authorization': f'Bearer {API_TOKEN}',
        'Content-Type': 'application/json'
    }
    
    url = f"{MAIN_SERVER_URL}/data_provider/api/fii-cnpjs/"
    
    try:
        response = requests.get(url, headers=headers, timeout=10)
        print(f"   Status: {response.status_code}")
        
        if response.status_code == 200:
            print("   ✅ Funcionou sem HMAC!")
        else:
            print(f"   ❌ Erro: {response.text}")
            
    except Exception as e:
        print(f"   ❌ Erro na requisição: {e}")

def main():
    """Executa testes de autenticação."""
    print("🧪 Teste de Autenticação HMAC")
    print(f"   Servidor: {MAIN_SERVER_URL}")
    print(f"   Token: {API_TOKEN[:10]}...")
    print(f"   HMAC Secret: {CRON_HMAC_SECRET[:10]}...")
    
    test_simple_auth()
    test_hmac_auth()
    
    print("\n💡 Dicas:")
    print("   1. Certifique-se de que o servidor Django foi reiniciado")
    print("   2. Verifique se CRON_HMAC_SECRET está no .env do Django")
    print("   3. Verifique se CRON_HMAC_DEBUG=true para ver logs detalhados")

if __name__ == "__main__":
    main()
