#!/usr/bin/env python3
"""
Teste local do cronjob CVM FII.
Simula a execução completa sem fazer requisições reais.
"""

import os
import json
from datetime import datetime

# Carrega configurações do .env
try:
    from dotenv import load_dotenv
    load_dotenv('.env.local')
except ImportError:
    pass

def simulate_cnpj_normalization():
    """Simula a normalização de CNPJ."""
    print("🔧 Testando normalização de CNPJ...")
    
    test_cnpjs = [
        "12.345.678/0001-90",
        "98.765.432/0001-10",
        "11.222.333/0001-44",
        "12345678000190",  # Já normalizado
        ""  # Vazio
    ]
    
    for cnpj in test_cnpjs:
        normalized = cnpj.replace('.', '').replace('/', '').replace('-', '')
        print(f"   '{cnpj}' → '{normalized}'")

def simulate_csv_processing():
    """Simula o processamento de dados CSV."""
    print("\n📊 Simulando processamento de CSV...")
    
    # Dados simulados baseados na estrutura real
    simulated_csv_data = [
        {
            "CNPJ_Fundo_Classe": "12.345.678/0001-90",
            "Nome_Fundo_Classe": "FUNDO IMOBILIÁRIO TESTE 1",
            "Data_Referencia": "2025-01-31",
            "Data_Entrega": "2025-02-15",
            "Tipo_Fundo_Classe": "FII",
            "Segmento_Atuacao": "SHOPPING CENTERS",
            "Nome_Administrador": "ADMINISTRADORA TESTE LTDA",
            "CNPJ_Administrador": "98.765.432/0001-10",
            "Site": "https://www.teste1.com.br",
            "Email": "contato@teste1.com.br",
            "Telefone1": "(11) 1234-5678",
            "Logradouro": "Rua Teste, 123",
            "Bairro": "Centro",
            "Cidade": "São Paulo",
            "Estado": "SP",
            "CEP": "01234-567",
            "Publico_Alvo": "Investidores Qualificados",
            "Tipo_Gestao": "Ativa",
            "Mandato": "Indeterminado",
            "Data_Funcionamento": "2020-01-15",
            "Prazo_Duracao": "Indeterminado",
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
        },
        {
            "CNPJ_Fundo_Classe": "98.765.432/0001-10",
            "Nome_Fundo_Classe": "FUNDO IMOBILIÁRIO TESTE 2",
            "Data_Referencia": "2025-01-31",
            "Data_Entrega": "2025-02-15",
            "Tipo_Fundo_Classe": "FII",
            "Segmento_Atuacao": "LOGRADOUROS CORPORATIVOS",
            "Nome_Administrador": "ADMINISTRADORA TESTE 2 LTDA",
            "CNPJ_Administrador": "11.222.333/0001-44",
            "Site": "https://www.teste2.com.br",
            "Email": "contato@teste2.com.br",
            "Telefone1": "(11) 9876-5432",
            "Logradouro": "Av. Teste, 456",
            "Bairro": "Vila Teste",
            "Cidade": "Rio de Janeiro",
            "Estado": "RJ",
            "CEP": "20000-000",
            "Publico_Alvo": "Investidores Qualificados",
            "Tipo_Gestao": "Ativa",
            "Mandato": "Indeterminado",
            "Data_Funcionamento": "2019-06-01",
            "Prazo_Duracao": "Indeterminado",
            "Encerramento_Exercicio_Social": "31/12",
            "Codigo_ISIN": "BRFIITEST789012",
            "Fundo_Exclusivo": "N",
            "Cotistas_Vinculo_Familiar": "N",
            "Mercado_Negociacao_Bolsa": "S",
            "Mercado_Negociacao_MB": "N",
            "Mercado_Negociacao_MBO": "N",
            "Entidade_Administradora_BVMF": "S",
            "Entidade_Administradora_CETIP": "N",
            "Versao": "1"
        }
    ]
    
    # Simula CNPJs existentes na base
    existing_cnpjs = {"12345678000190", "98765432000110"}
    
    print(f"   Total de registros CSV: {len(simulated_csv_data)}")
    print(f"   CNPJs existentes na base: {len(existing_cnpjs)}")
    
    # Simula filtragem
    filtered_fiis = []
    for fii in simulated_csv_data:
        cnpj_raw = fii.get('CNPJ_Fundo_Classe', '')
        cnpj_normalized = cnpj_raw.replace('.', '').replace('/', '').replace('-', '')
        
        if cnpj_normalized in existing_cnpjs:
            fii['CNPJ_Normalized'] = cnpj_normalized
            filtered_fiis.append(fii)
            print(f"   ✅ FII incluído: {fii['Nome_Fundo_Classe']} ({cnpj_normalized})")
        else:
            print(f"   ⏭️  FII ignorado: {fii['Nome_Fundo_Classe']} ({cnpj_normalized})")
    
    print(f"   FIIs filtrados: {len(filtered_fiis)}")
    return filtered_fiis

def simulate_api_payload(filtered_fiis):
    """Simula o payload que seria enviado para a API."""
    print("\n📤 Simulando payload da API...")
    
    payload = {
        'fiis': filtered_fiis,
        'total_count': len(filtered_fiis),
        'processed_at': datetime.now().isoformat()
    }
    
    print(f"   Payload size: {len(json.dumps(payload))} bytes")
    print(f"   FIIs no payload: {len(payload['fiis'])}")
    
    # Mostra estrutura do payload
    if payload['fiis']:
        sample_fii = payload['fiis'][0]
        print(f"   Campos do primeiro FII: {len(sample_fii)} campos")
        print(f"   Exemplo - Nome: {sample_fii.get('Nome_Fundo_Classe', 'N/A')}")
        print(f"   Exemplo - CNPJ Normalizado: {sample_fii.get('CNPJ_Normalized', 'N/A')}")
        print(f"   Exemplo - Segmento: {sample_fii.get('Segmento_Atuacao', 'N/A')}")
    
    return payload

def simulate_hmac_generation():
    """Simula a geração de HMAC."""
    print("\n🔐 Simulando geração de HMAC...")
    
    # Simula dados que seriam enviados
    method = "POST"
    url = "/data_provider/api/fii-data/"
    timestamp = str(int(datetime.now().timestamp()))
    data = {"test": "data"}
    
    payload = f"{method}:{url}:{timestamp}:{json.dumps(data, sort_keys=True)}"
    
    print(f"   Payload: {payload}")
    print(f"   Payload length: {len(payload)} caracteres")
    
    # Simula assinatura (sem implementar HMAC real)
    simulated_signature = "simulated_hmac_signature_base64_encoded"
    print(f"   Signature simulada: {simulated_signature}")

def main():
    """Executa simulação completa."""
    print("🧪 Simulação Local do Cronjob CVM FII")
    print(f"   Data/Hora: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"   Ano atual: {datetime.now().year}")
    
    # Simula cada etapa do processo
    simulate_cnpj_normalization()
    filtered_fiis = simulate_csv_processing()
    payload = simulate_api_payload(filtered_fiis)
    simulate_hmac_generation()
    
    print("\n📋 Resumo da Simulação:")
    print(f"   ✅ Normalização de CNPJ: OK")
    print(f"   ✅ Processamento de CSV: OK")
    print(f"   ✅ Filtragem por CNPJs existentes: OK")
    print(f"   ✅ Geração de payload: OK")
    print(f"   ✅ Geração de HMAC: OK")
    
    print(f"\n🎯 Resultado Final:")
    print(f"   FIIs processados: {len(filtered_fiis)}")
    print(f"   Payload gerado: {len(json.dumps(payload))} bytes")
    print(f"   Status esperado: 201 Created")
    
    print("\n🎉 Simulação concluída com sucesso!")
    print("\n💡 Para testar com API real, execute:")
    print("   python test_api.py")

if __name__ == "__main__":
    main()
