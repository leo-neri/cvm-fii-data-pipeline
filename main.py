import asyncio
import datetime as dt
import os
import requests
import zipfile
import csv
import tempfile
import json
import re
from typing import Optional, List, Dict, Set, Tuple
from io import StringIO

# Carrega .env.local se existir (para testes locais)
try:
    from dotenv import load_dotenv
    load_dotenv('.env.local')
except ImportError:
    pass

# ====== CONFIG ======
MAIN_SERVER_URL = os.getenv('MAIN_SERVER_URL', 'http://localhost:8000')
API_TOKEN = os.getenv('API_TOKEN', 'your-secret-token')
CRON_HMAC_SECRET = os.getenv('CRON_HMAC_SECRET')
CRON_HMAC_DEBUG = os.getenv('CRON_HMAC_DEBUG', 'false').lower() == 'true'
OUTPUT_DIR = "fii_downloads"
CVM_BASE_URL = "https://dados.cvm.gov.br/dados/FII/DOC/INF_MENSAL/DADOS"
CVM_GERAL_FILENAME_TEMPLATE = "inf_mensal_fii_geral_{year}.csv"
CVM_COMPLEMENTO_FILENAME_TEMPLATE = "inf_mensal_fii_complemento_{year}.csv"
CURRENT_YEAR = dt.datetime.now().year

# Debug: mostra configurações importantes
print(f"🔧 Configurações:")
print(f"   MAIN_SERVER_URL: {MAIN_SERVER_URL}")
print(f"   CVM_BASE_URL: {CVM_BASE_URL}")
print(f"   CURRENT_YEAR: {CURRENT_YEAR}")
print(f"   CRON_HMAC_DEBUG: {CRON_HMAC_DEBUG}")

os.makedirs(OUTPUT_DIR, exist_ok=True)

def normalize_cnpj(cnpj: str) -> str:
    """Remove pontos e traços do CNPJ."""
    if not cnpj:
        return ""
    return re.sub(r'\D', '', cnpj)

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

def make_authenticated_request(method: str, url: str, data: Optional[Dict] = None) -> requests.Response:
    """Faz requisição autenticada com HMAC (se configurado) ou apenas Bearer token."""
    import time, uuid, hashlib, hmac, base64
    from urllib.parse import urlparse
    
    headers = {
        'Content-Type': 'application/json',
        'X-Forwarded-Proto': 'https',  # Evita redirect 301 -> https em rede interna Render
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
            # Serializa JSON garantindo que o corpo assinado seja igual ao enviado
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
        body_to_send = None
        if data is not None:
            body_to_send = json.dumps(data, separators=(',', ':'), ensure_ascii=False)
        response = requests.post(
            url,
            headers=headers,
            data=body_to_send.encode('utf-8') if body_to_send else None,
            timeout=30,
            allow_redirects=False
        )
    else:
        raise ValueError(f"Método HTTP não suportado: {method}")
    
    # Verifica se houve redirect
    if response.status_code in (301, 302, 307, 308):
        print(f"⚠️ Redirect {response.status_code} para {response.headers.get('Location')} — verifique SECURE_SSL_REDIRECT e X-Forwarded-Proto")
    
    response.raise_for_status()
    return response

def get_existing_fii_cnpjs() -> Set[str]:
    """Busca CNPJs de FIIs existentes na nossa base."""
    print("📋 Buscando CNPJs de FIIs existentes na base...")
    
    url = f"{MAIN_SERVER_URL}/data_provider/api/fii-cnpjs/"
    response = make_authenticated_request('GET', url)
    
    cnpjs_data = response.json()
    cnpjs = set(cnpjs_data.get('cnpjs', []))
    
    print(f"✅ Encontrados {len(cnpjs)} CNPJs de FIIs na base")
    if cnpjs:
        print(f"   Exemplos: {list(cnpjs)[:3]}")
    return cnpjs

def download_fii_zip() -> bytes:
    """Baixa o arquivo ZIP de dados de FIIs da CVM."""
    print("📥 Baixando arquivo ZIP de dados de FIIs da CVM...")
    
    zip_filename = f"inf_mensal_fii_{CURRENT_YEAR}.zip"
    zip_url = f"{CVM_BASE_URL}/{zip_filename}"
    
    print(f"   URL: {zip_url}")
    
    response = requests.get(zip_url, timeout=120)
    response.raise_for_status()
    
    zip_content = response.content
    print(f"✅ Download concluído. Tamanho: {len(zip_content)} bytes")
    
    return zip_content

def extract_csv_from_zip(zip_content: bytes, target_filename: str) -> str:
    """Extrai um arquivo CSV específico do ZIP."""
    print(f"📂 Extraindo {target_filename} do arquivo ZIP...")
    
    with tempfile.NamedTemporaryFile() as temp_zip:
        temp_zip.write(zip_content)
        temp_zip.flush()
        
        with zipfile.ZipFile(temp_zip.name, 'r') as zip_file:
            if target_filename not in zip_file.namelist():
                raise FileNotFoundError(f"Arquivo {target_filename} não encontrado no ZIP")
            
            with zip_file.open(target_filename) as csv_file:
                # Tenta diferentes encodings para lidar com caracteres especiais
                content_bytes = csv_file.read()
                
                # Tenta UTF-8 primeiro
                try:
                    content = content_bytes.decode('utf-8')
                except UnicodeDecodeError:
                    # Se falhar, tenta UTF-8 com BOM
                    try:
                        content = content_bytes.decode('utf-8-sig')
                    except UnicodeDecodeError:
                        # Se ainda falhar, tenta latin-1 (ISO-8859-1)
                        try:
                            content = content_bytes.decode('latin-1')
                        except UnicodeDecodeError:
                            # Último recurso: ignora erros de encoding
                            content = content_bytes.decode('utf-8', errors='ignore')
                
                print(f"✅ {target_filename} extraído. Tamanho: {len(content)} caracteres")
                return content

def parse_csv_content(csv_content: str) -> Tuple[List[Dict[str, str]], List[str]]:
    """Processa o conteúdo CSV e retorna lista de dicionários e lista de headers."""
    # Atualiza o limite de tamanho dos campos CSV mantendo o valor original para restauração
    original_limit = csv.field_size_limit()
    csv.field_size_limit(1000000)  # 1MB por campo
    
    try:
        csv_reader = csv.DictReader(StringIO(csv_content), delimiter=';')
        headers = [header.strip() for header in (csv_reader.fieldnames or [])]
        
        result = []
        for row in csv_reader:
            # Remove espaços em branco dos valores
            cleaned_row = {}
            for key, value in row.items():
                clean_key = key.strip() if key else ''
                clean_value = value.strip() if value else ''
                cleaned_row[clean_key] = clean_value
            result.append(cleaned_row)
        
        return result, headers
        
    finally:
        # Restaura o limite original
        csv.field_size_limit(original_limit)

def _parse_reference_date(value: str) -> dt.date:
    try:
        return dt.datetime.strptime(value, '%Y-%m-%d').date()
    except Exception:
        return dt.date.min


def filter_fiis_by_cnpjs(all_fiis: List[Dict[str, str]], existing_cnpjs: Set[str]) -> List[Dict[str, str]]:
    """Filtra FIIs pelos CNPJs existentes na base e remove duplicados mantendo o mais recente."""
    print("🔍 Filtrando FIIs pelos CNPJs existentes na base...")
    
    fiis_by_cnpj: Dict[str, Dict[str, str]] = {}
    duplicates = 0
    
    for fii in all_fiis:
        cnpj_raw = fii.get('CNPJ_Fundo_Classe', '')
        cnpj_normalized = normalize_cnpj(cnpj_raw)
        
        if cnpj_normalized not in existing_cnpjs:
            continue
        
        reference_date = _parse_reference_date(fii.get('Data_Referencia', ''))
        fii['CNPJ_Normalized'] = cnpj_normalized
        
        stored = fiis_by_cnpj.get(cnpj_normalized)
        if stored is None or reference_date >= _parse_reference_date(stored.get('Data_Referencia', '')):
            if stored is not None:
                duplicates += 1
            fiis_by_cnpj[cnpj_normalized] = fii
        else:
            duplicates += 1
    
    filtered_fiis = list(fiis_by_cnpj.values())
    print(f"✅ Filtrados {len(filtered_fiis)} FIIs de {len(all_fiis)} total ({duplicates} registros duplicados ignorados)")
    return filtered_fiis

def send_fii_data_to_api(fiis_data: List[Dict[str, str]]) -> bool:
    """Envia dados dos FIIs para a API em uma única requisição."""
    print("📤 Enviando dados dos FIIs para a API...")
    
    if not fiis_data:
        print("⚠️  Nenhum dado para enviar")
        return True
    
    url = f"{MAIN_SERVER_URL}/data_provider/api/fii-data/"
    payload = {
        'fiis': fiis_data,
        'total_count': len(fiis_data),
        'processed_at': dt.datetime.now().isoformat()
    }
    
    try:
        response = make_authenticated_request('POST', url, payload)
        
        if response.status_code == 201:
            print("✅ Dados enviados com sucesso")
            return True
        else:
            print(f"❌ Falha ao enviar dados: {response.status_code}")
            print(f"   Resposta: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Erro ao enviar dados: {e}")
        return False

async def main():
    """Função principal do cronjob."""
    print("🚀 Iniciando cronjob de extração de dados de FIIs da CVM")
    print(f"   Data/Hora: {dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    try:
        # 1. Buscar CNPJs existentes na nossa base
        existing_cnpjs = get_existing_fii_cnpjs()
        
        if not existing_cnpjs:
            print("⚠️  Nenhum CNPJ de FII encontrado na base. Abortando execução.")
            return
        
        # 2. Baixar arquivo ZIP da CVM
        zip_content = download_fii_zip()
        
        # 3. Extrair CSVs principais
        geral_filename = CVM_GERAL_FILENAME_TEMPLATE.format(year=CURRENT_YEAR)
        complemento_filename = CVM_COMPLEMENTO_FILENAME_TEMPLATE.format(year=CURRENT_YEAR)
        csv_geral_content = extract_csv_from_zip(zip_content, geral_filename)
        csv_complemento_content = extract_csv_from_zip(zip_content, complemento_filename)
        
        # 4. Processar CSVs
        geral_rows, geral_headers = parse_csv_content(csv_geral_content)
        complemento_rows, complemento_headers = parse_csv_content(csv_complemento_content)
        print(f"✅ Processamento concluído: Geral={len(geral_rows)} registros, Complemento={len(complemento_rows)} registros")
        print(f"   Colunas complemento disponíveis ({len(complemento_headers)}): {complemento_headers[:10]}...")
        
        # 5. Indexa complemento por CNPJ + Data_Referencia
        complemento_index: Dict[Tuple[str, str], Dict[str, str]] = {}
        missing_metric_fields = set()
        expected_metric_fields = {
            'Valor_Ativo', 'Patrimonio_Liquido', 'Cotas_Emitidas',
            'Valor_Patrimonial_Cotas', 'Percentual_Despesas_Taxa_Administracao',
            'Percentual_Despesas_Agente_Custodiante', 'Percentual_Rentabilidade_Efetiva_Mes',
            'Percentual_Rentabilidade_Patrimonial_Mes', 'Percentual_Dividend_Yield_Mes',
            'Percentual_Amortizacao_Cotas_Mes', 'Total_Numero_Cotistas',
            'Data_Informacao_Numero_Cotistas'
        }
        for row in complemento_rows:
            cnpj = normalize_cnpj(row.get('CNPJ_Fundo_Classe', ''))
            data_referencia = row.get('Data_Referencia', '')
            if not cnpj or not data_referencia:
                continue
            complemento_index[(cnpj, data_referencia)] = row
            missing_metric_fields.update(expected_metric_fields.difference(row.keys()))
        if missing_metric_fields:
            print(f"⚠️  Campos de métricas ausentes no complemento: {sorted(missing_metric_fields)}")
        
        # 6. Mescla dados geral + complemento
        merged_fiis: List[Dict[str, str]] = []
        merged_without_metrics = 0
        for fii in geral_rows:
            cnpj_raw = fii.get('CNPJ_Fundo_Classe', '')
            cnpj_normalized = normalize_cnpj(cnpj_raw)
            if not cnpj_normalized:
                continue
            data_ref = fii.get('Data_Referencia', '')
            complemento_row = complemento_index.get((cnpj_normalized, data_ref))
            if complemento_row:
                merged_row = {**fii, **complemento_row}
            else:
                merged_row = {**fii}
                merged_without_metrics += 1
            merged_fiis.append(merged_row)
        
        print(f"✅ Mescla concluída: {len(merged_fiis)} FIIs (sem complemento: {merged_without_metrics})")
        if merged_without_metrics:
            print("⚠️  Aviso: alguns FIIs não possuem dados complementares de métricas")
        
        # 7. Filtrar pelos CNPJs existentes
        filtered_fiis = filter_fiis_by_cnpjs(merged_fiis, existing_cnpjs)
        
        if not filtered_fiis:
            print("⚠️  Nenhum FII encontrado com CNPJs da nossa base.")
            return
        
        # 8. Enviar dados para a API
        success = send_fii_data_to_api(filtered_fiis)
        if not success:
            raise Exception("Falha ao enviar dados para a API")
        
        print("🎉 Cronjob executado com sucesso!")
        
    except Exception as e:
        print(f"❌ Erro durante execução do cronjob: {e}")
        raise

if __name__ == "__main__":
    asyncio.run(main())
