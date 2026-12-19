#!/usr/bin/env python3
"""
Teste para validar HMAC no lado do servidor Django.
"""

import os
import hmac
import hashlib
import base64
import time
import uuid
import json
from urllib.parse import urlparse

# Carrega configurações do .env
try:
    from dotenv import load_dotenv
    load_dotenv('.env.local')
except ImportError:
    pass

CRON_HMAC_SECRET = os.getenv('CRON_HMAC_SECRET', 'local-dev-secret-please-change')

def validate_hmac_server_side(method: str, path: str, body_bytes: bytes, timestamp: str, nonce: str, signature: str) -> bool:
    """Valida HMAC do lado do servidor (simulando Django)."""
    
    # Converte secret para bytes (igual ao Django)
    try:
        secret_bytes = base64.b64decode(CRON_HMAC_SECRET, validate=True)
    except Exception:
        secret_bytes = CRON_HMAC_SECRET.encode('utf-8')
    
    # Calcula hash do body
    body_hash = hashlib.sha256(body_bytes or b'').hexdigest()
    
    # Normaliza path (igual ao Django)
    parsed = urlparse(path)
    sign_path = parsed.path if parsed.path else path
    
    # String para assinar (igual ao Django)
    string_to_sign = f"{method}|{sign_path}|{body_hash}|{timestamp}|{nonce}".encode('utf-8')
    
    # Gera HMAC esperado
    mac = hmac.new(secret_bytes, string_to_sign, hashlib.sha256).digest()
    expected_sig = base64.b64encode(mac).decode('ascii')
    
    # Compara assinaturas
    print(f"   Comparação detalhada:")
    print(f"   Recebida: '{signature}'")
    print(f"   Esperada: '{expected_sig}'")
    print(f"   Iguais (==): {signature == expected_sig}")
    print(f"   Iguais (compare_digest): {hmac.compare_digest(signature, expected_sig)}")
    
    valid = hmac.compare_digest(signature, expected_sig)
    
    print(f"🔐 Validação HMAC:")
    print(f"   Method: {method}")
    print(f"   Path: {sign_path}")
    print(f"   Body Hash: {body_hash}")
    print(f"   Timestamp: {timestamp}")
    print(f"   Nonce: {nonce}")
    print(f"   Signature recebida: {signature[:24]}...")
    print(f"   Signature esperada: {expected_sig[:24]}...")
    print(f"   Válido: {valid}")
    
    return valid

def test_hmac_validation():
    """Testa validação HMAC com dados reais."""
    print("🧪 Testando validação HMAC...")
    
    # Dados do teste atual
    method = "POST"
    path = "/data_provider/api/fii-data/"
    body_data = {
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
    body_bytes = json.dumps(body_data, sort_keys=True).encode('utf-8')
    timestamp = "1758711962"
    nonce = "4afb8a1d-1a97-4cdd-bc00-ac5b34be1a65"
    signature = "Z4IwZR3Sm6Hq9rU7Y+ukFvrR..."
    
    # Valida HMAC
    valid = validate_hmac_server_side(method, path, body_bytes, timestamp, nonce, signature)
    
    if valid:
        print("✅ HMAC válido!")
    else:
        print("❌ HMAC inválido!")
        
        # Tenta com diferentes variações
        print("\n🔍 Testando variações...")
        
        # Testa com path diferente
        path_variations = [
            "/data_provider/api/fii-data/",
            "/data_provider/api/fii-data",
            "data_provider/api/fii-data/",
            "data_provider/api/fii-data"
        ]
        
        for test_path in path_variations:
            print(f"\n   Testando path: {test_path}")
            test_valid = validate_hmac_server_side(method, test_path, body_bytes, timestamp, nonce, signature)
            if test_valid:
                print(f"   ✅ Funcionou com path: {test_path}")
                break

def main():
    """Executa teste de validação HMAC."""
    print("🧪 Teste de Validação HMAC")
    print(f"   Secret: {CRON_HMAC_SECRET[:10]}...")
    
    test_hmac_validation()

if __name__ == "__main__":
    main()
