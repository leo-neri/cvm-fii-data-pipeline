#!/usr/bin/env python3
"""
Teste End-to-End completo do serviço CVM FII Cronjob.
Verifica todo o fluxo: download → processamento → filtragem → envio → criação no BD
"""

import os
import sys
import json
import requests
import tempfile
import zipfile
import csv
from datetime import datetime, date
from io import StringIO
from typing import Dict, List, Set

# Adiciona o diretório pai ao path para importar módulos do projeto Django
# sys.path.append('<path-to-main-api>')

# Configura Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'alphaadvisor_project.settings')
import django
django.setup()

from core.models import BaseAsset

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
CVM_BASE_URL = os.getenv('CVM_BASE_URL', 'https://dados.cvm.gov.br/dados/FII/DOC/INF_MENSAL/DADOS')
CURRENT_YEAR = os.getenv('CURRENT_YEAR', str(datetime.now().year))

def normalize_cnpj(cnpj: str) -> str:
    """Remove pontos e traços do CNPJ."""
    if not cnpj:
        return ''
    return ''.join(filter(str.isdigit, cnpj))

def make_authenticated_request(method: str, url: str, data=None):
    """Faz requisição autenticada com HMAC."""
    import time, uuid, hashlib, hmac, base64
    from urllib.parse import urlparse
    
    headers = {
        'Content-Type': 'application/json',
        'X-Forwarded-Proto': 'https',
    }
    
    if not CRON_HMAC_SECRET:
        if API_TOKEN and API_TOKEN != 'your-secret-token':
            headers['Authorization'] = f'Bearer {API_TOKEN}'
        else:
            print("⚠️  Sem autenticação (sem HMAC nem API_TOKEN)")
    else:
        try:
            secret_bytes = base64.b64decode(CRON_HMAC_SECRET, validate=True)
        except Exception:
            secret_bytes = CRON_HMAC_SECRET.encode('utf-8')
        
        timestamp = str(int(time.time()))
        nonce = str(uuid.uuid4())
        
        body_bytes = b''
        body_str = ''
        if data is not None:
            body_str = json.dumps(data, separators=(',', ':'), ensure_ascii=False)
            body_bytes = body_str.encode('utf-8')
        
        body_hash = hashlib.sha256(body_bytes).hexdigest()
        
        parsed = urlparse(url)
        sign_path = parsed.path if parsed.path else url
        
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

def test_get_existing_cnpjs() -> Set[str]:
    """Testa GET /api/fii-cnpjs/ e retorna CNPJs existentes."""
    print("📋 Testando GET /api/fii-cnpjs/...")
    
    url = f"{MAIN_SERVER_URL}/data_provider/api/fii-cnpjs/"
    response = make_authenticated_request('GET', url)
    
    if response.status_code != 200:
        print(f"❌ Erro no GET: {response.status_code} - {response.text}")
        return set()
    
    data = response.json()
    cnpjs = set(data.get('cnpjs', []))
    
    print(f"✅ Encontrados {len(cnpjs)} CNPJs na base")
    if cnpjs:
        print(f"   Exemplos: {list(cnpjs)[:3]}")
    
    return cnpjs

def test_download_and_process_cvm_data() -> List[Dict[str, str]]:
    """Testa download e processamento dos dados da CVM."""
    print("📥 Testando download e processamento dos dados da CVM...")
    
    # 1. Download do ZIP
    zip_filename = f"inf_mensal_fii_{CURRENT_YEAR}.zip"
    zip_url = f"{CVM_BASE_URL}/{zip_filename}"
    
    print(f"   Baixando: {zip_url}")
    response = requests.get(zip_url, timeout=120)
    response.raise_for_status()
    
    zip_content = response.content
    print(f"✅ Download concluído. Tamanho: {len(zip_content)} bytes")
    
    # 2. Extração do CSV
    print("📂 Extraindo CSV do ZIP...")
    with tempfile.NamedTemporaryFile() as temp_zip:
        temp_zip.write(zip_content)
        temp_zip.flush()
        
        with zipfile.ZipFile(temp_zip.name, 'r') as zip_file:
            csv_filename = f"inf_mensal_fii_geral_{CURRENT_YEAR}.csv"
            
            if csv_filename not in zip_file.namelist():
                csv_files = [f for f in zip_file.namelist() if f.endswith('.csv')]
                if not csv_files:
                    raise FileNotFoundError("Nenhum arquivo CSV encontrado no ZIP")
                csv_filename = csv_files[0]
                print(f"⚠️  Arquivo específico não encontrado, usando: {csv_filename}")
            
            with zip_file.open(csv_filename) as csv_file:
                content_bytes = csv_file.read()
                
                try:
                    content = content_bytes.decode('utf-8')
                except UnicodeDecodeError:
                    try:
                        content = content_bytes.decode('utf-8-sig')
                    except UnicodeDecodeError:
                        try:
                            content = content_bytes.decode('latin-1')
                        except UnicodeDecodeError:
                            content = content_bytes.decode('utf-8', errors='ignore')
                
                print(f"✅ CSV extraído. Tamanho: {len(content)} caracteres")
    
    # 3. Processamento do CSV
    print("📊 Processando conteúdo do CSV...")
    csv.field_size_limit(1000000)
    
    try:
        csv_reader = csv.DictReader(StringIO(content), delimiter=';')
        
        result = []
        for row in csv_reader:
            cleaned_row = {}
            for key, value in row.items():
                clean_key = key.strip() if key else ''
                clean_value = value.strip() if value else ''
                cleaned_row[clean_key] = clean_value
            result.append(cleaned_row)
        
        print(f"✅ Processamento concluído. {len(result)} registros encontrados")
        return result
        
    finally:
        csv.field_size_limit()

def test_filter_and_send_data(all_fiis: List[Dict[str, str]], existing_cnpjs: Set[str]) -> bool:
    """Testa filtragem e envio dos dados."""
    print("🔍 Testando filtragem e envio dos dados...")
    
    # Filtra FIIs pelos CNPJs existentes
    filtered_fiis = []
    fiis_by_cnpj = {}
    
    for fii in all_fiis:
        cnpj_raw = fii.get('CNPJ_Fundo_Classe', '')
        cnpj_normalized = normalize_cnpj(cnpj_raw)
        
        if cnpj_normalized not in existing_cnpjs:
            continue
        
        try:
            reference_date = datetime.strptime(fii.get('Data_Referencia', ''), '%Y-%m-%d').date()
        except:
            reference_date = date.min
        
        fii['CNPJ_Normalized'] = cnpj_normalized
        
        stored = fiis_by_cnpj.get(cnpj_normalized)
        if stored is None or reference_date >= datetime.strptime(stored.get('Data_Referencia', ''), '%Y-%m-%d').date():
            fiis_by_cnpj[cnpj_normalized] = fii
    
    filtered_fiis = list(fiis_by_cnpj.values())
    print(f"✅ Filtrados {len(filtered_fiis)} FIIs únicos")
    
    if not filtered_fiis:
        print("⚠️  Nenhum FII encontrado para enviar")
        return True
    
    # Envia dados para a API
    print("📤 Enviando dados para a API...")
    url = f"{MAIN_SERVER_URL}/data_provider/api/fii-data/"
    
    payload = {
        'fiis': filtered_fiis,
        'total_count': len(filtered_fiis),
        'processed_at': datetime.now().isoformat()
    }
    
    response = make_authenticated_request('POST', url, payload)
    
    if response.status_code == 201:
        data = response.json()
        print(f"✅ Dados enviados com sucesso!")
        print(f"   Processados: {data.get('processed', 0)}")
        print(f"   Criados: {data.get('created', 0)}")
        print(f"   Atualizados: {data.get('updated', 0)}")
        return True
    else:
        print(f"❌ Erro no POST: {response.status_code} - {response.text}")
        return False

def test_database_verification(filtered_fiis: List[Dict[str, str]]) -> bool:
    """Verifica se os objetos foram realmente criados/atualizados no banco."""
    print("🗄️  Verificando objetos no banco de dados...")
    
    if not filtered_fiis:
        print("⚠️  Nenhum FII para verificar")
        return True
    
    # Pega alguns CNPJs para verificar
    test_cnpjs = [fii['CNPJ_Normalized'] for fii in filtered_fiis[:5]]
    
    verified_count = 0
    for cnpj in test_cnpjs:
        try:
            asset = BaseAsset.objects.get(identifier=cnpj, asset_type='real_estate')
            
            # Verifica se tem metadados
            if asset.metadata:
                print(f"✅ {asset.asset_name} ({cnpj}) - Metadados: OK")
                verified_count += 1
            else:
                print(f"⚠️  {asset.asset_name} ({cnpj}) - Sem metadados")
                
        except BaseAsset.DoesNotExist:
            print(f"❌ FII não encontrado no BD: {cnpj}")
    
    print(f"✅ Verificação concluída: {verified_count}/{len(test_cnpjs)} FIIs verificados")
    return verified_count > 0

def run_e2e_test():
    """Executa o teste end-to-end completo."""
    print("🧪 Iniciando Teste End-to-End do CVM FII Cronjob")
    print(f"   Servidor: {MAIN_SERVER_URL}")
    print(f"   Ano: {CURRENT_YEAR}")
    print(f"   Data/Hora: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    try:
        # 1. Testa GET CNPJs
        existing_cnpjs = test_get_existing_cnpjs()
        if not existing_cnpjs:
            print("❌ Falha: Nenhum CNPJ encontrado na base")
            return False
        
        # 2. Testa download e processamento
        all_fiis = test_download_and_process_cvm_data()
        if not all_fiis:
            print("❌ Falha: Nenhum FII processado da CVM")
            return False
        
        # 3. Testa filtragem e envio
        success = test_filter_and_send_data(all_fiis, existing_cnpjs)
        if not success:
            print("❌ Falha: Erro no envio dos dados")
            return False
        
        # 4. Verifica banco de dados
        filtered_fiis = [fii for fii in all_fiis if normalize_cnpj(fii.get('CNPJ_Fundo_Classe', '')) in existing_cnpjs]
        db_success = test_database_verification(filtered_fiis)
        if not db_success:
            print("❌ Falha: Objetos não encontrados no banco")
            return False
        
        print("\n🎉 Teste End-to-End concluído com SUCESSO!")
        print("✅ Todos os componentes funcionando corretamente")
        return True
        
    except Exception as e:
        print(f"\n❌ Erro durante o teste E2E: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = run_e2e_test()
    sys.exit(0 if success else 1)
