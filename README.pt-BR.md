# CVM FII Cronjob

Serviço externo para extração de dados de Fundos de Investimento Imobiliário (FIIs) da CVM.

## 📋 Visão Geral

Este cronjob baixa dados mensais de FIIs diretamente da CVM, processa apenas os FIIs que já existem na nossa base de dados, e envia os dados atualizados para a API principal.

## 🔄 Fluxo de Execução

1. **GET /api/fii-cnpjs/** → Busca CNPJs de FIIs existentes na nossa base
2. **Download ZIP** → `inf_mensal_fii_2025.zip` da CVM
3. **Extração CSV** → `inf_mensal_fii_geral_2025.csv`
4. **Processamento** → Normalização CNPJ + filtro por CNPJs existentes
5. **POST /api/fii-data/** → Envio dos dados processados
6. **Resposta 201** → Confirmação de criação/atualização

## 📁 Estrutura de Arquivos

```
cvm_fii_cronjob/
├── main.py              # Lógica principal do cronjob
├── .env.example         # Exemplo de configuração
├── requirements.txt     # Dependências Python
├── test_api.py         # Testes da API
├── README.md           # Esta documentação
└── fii_downloads/      # Diretório de downloads (criado automaticamente)
```

## ⚙️ Configuração

### Variáveis de Ambiente

```bash
# URL do servidor principal
MAIN_SERVER_URL=https://your-server.example.com

# Token de autenticação da API
API_TOKEN=your-secret-token

# Secret para HMAC (opcional, mas recomendado)
CRON_HMAC_SECRET=base64-or-plain-secret

# Debug HMAC (opcional)
CRON_HMAC_DEBUG=false
```

### Instalação

```bash
# Instalar dependências
pip install -r requirements.txt

# Configurar variáveis de ambiente
cp .env.example .env.local
# Editar .env.local com suas configurações
```

## 🚀 Execução

### Local

```bash
python main.py
```

### Render (Cronjob)

Configure no Render como cronjob semanal:
- **Schedule**: `0 9 * * 1` (segunda-feira às 9h)
- **Command**: `python main.py`

## 📊 Dados Processados

### Campos Principais do CSV CVM

| Campo CVM | Descrição | Tipo |
|-----------|-----------|------|
| `CNPJ_Fundo_Classe` | CNPJ do fundo (com formatação) | varchar(20) |
| `Nome_Fundo_Classe` | Nome do fundo | varchar(255) |
| `Data_Referencia` | Data de referência | date |
| `Data_Entrega` | Data de entrega | date |
| `Quantidade_Cotas_Emitidas` | Quantidade de cotas | nvarchar(4000) |
| `Tipo_Fundo_Classe` | Tipo do fundo | varchar(25) |
| `Segmento_Atuacao` | Segmento de atuação | varchar(255) |
| `Nome_Administrador` | Nome do administrador | varchar(255) |
| `CNPJ_Administrador` | CNPJ do administrador | varchar(20) |
| `Site` | Site do fundo | varchar(255) |
| `Email` | Email de contato | varchar(255) |
| `Telefone1` | Telefone principal | varchar(255) |
| `Logradouro` | Endereço - logradouro | varchar(255) |
| `Complemento` | Endereço - complemento | varchar(255) |
| `Bairro` | Endereço - bairro | varchar(255) |
| `Cidade` | Endereço - cidade | varchar(255) |
| `Estado` | Endereço - estado | varchar(255) |
| `CEP` | Endereço - CEP | varchar(10) |
| `Publico_Alvo` | Público-alvo | varchar(255) |
| `Tipo_Gestao` | Tipo de gestão | varchar(255) |
| `Mandato` | Mandato | varchar(255) |
| `Data_Funcionamento` | Data de funcionamento | date |
| `Prazo_Duracao` | Prazo de duração | varchar(255) |
| `Data_Prazo_Duracao` | Data do prazo de duração | date |
| `Encerramento_Exercicio_Social` | Encerramento do exercício social | varchar(20) |
| `Codigo_ISIN` | Código ISIN | varchar(255) |
| `Fundo_Exclusivo` | Indica se é fundo exclusivo | varchar(1) |
| `Cotistas_Vinculo_Familiar` | Vínculo familiar dos cotistas | varchar(1) |
| `Mercado_Negociacao_Bolsa` | Negociação na bolsa | varchar(1) |
| `Mercado_Negociacao_MB` | Negociação no MB | varchar(1) |
| `Mercado_Negociacao_MBO` | Negociação no MBO | varchar(1) |
| `Entidade_Administradora_BVMF` | Administradora BVMF | varchar(1) |
| `Entidade_Administradora_CETIP` | Administradora CETIP | varchar(1) |
| `Versao` | Versão do documento | tinyint(3) |

### Normalização de CNPJ

- **Entrada**: `12.345.678/0001-90`
- **Saída**: `12345678000190`

## 🔐 Autenticação

### HMAC Signature

O cronjob usa HMAC-SHA256 para autenticação:

```
Payload: "POST:/api/fii-data/:timestamp:{json_data}"
Signature: HMAC-SHA256(payload, secret)
```

### Headers

```http
Authorization: Bearer {API_TOKEN}
Content-Type: application/json
X-Timestamp: {timestamp}
X-Signature: {hmac_signature}
```

## 🧪 Testes

### Teste da API

```bash
python test_api.py
```

### Teste Manual

```bash
# Testar download do ZIP
curl -O "https://dados.cvm.gov.br/dados/FII/DOC/INF_MENSAL/DADOS/inf_mensal_fii_2025.zip"

# Testar endpoint de CNPJs
curl -H "Authorization: Bearer {token}" \
     "https://your-server.com/data_provider/api/fii-cnpjs/"
```

## 📝 Logs

O cronjob produz logs estruturados:

```
🔧 Configurações:
   MAIN_SERVER_URL: https://your-server.com
   CVM_BASE_URL: https://dados.cvm.gov.br/dados/FII/DOC/INF_MENSAL/DADOS
   CURRENT_YEAR: 2025

📋 Buscando CNPJs de FIIs existentes na base...
✅ Encontrados 150 CNPJs de FIIs na base

📥 Baixando arquivo ZIP de dados de FIIs da CVM...
   URL: https://dados.cvm.gov.br/dados/FII/DOC/INF_MENSAL/DADOS/inf_mensal_fii_2025.zip
✅ Download concluído. Tamanho: 2048576 bytes

📂 Extraindo CSV do arquivo ZIP...
✅ CSV extraído. Tamanho: 1024000 caracteres

📊 Processando conteúdo do CSV...
✅ Processamento concluído. 500 registros encontrados

🔍 Filtrando FIIs pelos CNPJs existentes na base...
✅ Filtrados 120 FIIs de 500 total

📤 Enviando dados dos FIIs para a API...
✅ Dados enviados com sucesso! Status: 201 Created

🎉 Cronjob executado com sucesso!
```

## ⚠️ Tratamento de Erros

- **Falha no download**: Raise exception para detectar problema
- **CSV corrompido**: Raise exception para detectar problema
- **Falha na API**: Raise exception para detectar problema
- **CNPJ inválido**: Log de erro, continua processamento
- **Dados incompletos**: Log de erro, continua processamento

## 🔄 Frequência

- **Execução**: 1x por semana (segunda-feira às 9h)
- **Configuração**: No Render como cronjob
- **Dados**: Sempre do ano atual

## 📞 Suporte

Para problemas ou dúvidas:
1. Verificar logs do cronjob
2. Testar endpoints da API
3. Verificar configurações de ambiente
4. Consultar documentação da CVM
