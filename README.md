# MCP Relational Database Bridge

**Servidor MCP para consultas seguras a banco de dados PostgreSQL com camada de protecao baseada em Abstract Syntax Tree (AST)**

---

## 1. OBJETIVO DO PROGRAMA

O **MCP Relational Database Bridge** e um servidor desenvolvido em Python que implementa o protocolo Model Context Protocol (MCP) para permitir que Large Language Models (LLMs) consultem bancos de dados relacionais PostgreSQL de forma segura e controlada.

O sistema funciona como um intermediario entre o agente de inteligencia artificial e o banco de dados. Toda consulta SQL gerada pela IA passa por um pipeline de validacao sintatica que:

- Verifica se o comando e estritamente do tipo SELECT (somente leitura)
- Bloqueia qualquer instrucao DDL ou DML que possa modificar, deletar ou corromper dados
- Garante a presenca de limite de linhas (LIMIT) para evitar sobrecarga no banco
- Intercepta tentativas de injecao de multiplos comandos

Isso possibilita que engenheiros, analistas e ferramentas de IA explorem dados corporativos em linguagem natural sem riscos de alteracao ou perda de informacoes.

---

## 2. REQUISITOS DO SISTEMA

### Hardware
- Processador: 1 nucleo (2+ recomendado)
- Memoria RAM: 512 MB minimo (1 GB recomendado)
- Disco: 100 MB para instalacao

### Software
- Sistema Operacional: Windows 10/11, Linux (Ubuntu 20.04+, Debian 11+, CentOS 8+), macOS 12+
- Python: Versao 3.11 ou superior
- PostgreSQL: 12+ (ou banco Neon DB compativel)

---

## 3. ESPECIFICACOES TECNICAS

### Stack de Tecnologias

| Componente             | Tecnologia                | Funcao                                    |
|------------------------|---------------------------|-------------------------------------------|
| Linguagem              | Python 3.12               | Runtime principal                         |
| Protocolo MCP          | mcp (SDK oficial Python)  | Comunicacao com LLMs via stdio            |
| Parser SQL             | sqlparse 0.5.x            | Parsing e construcao da AST               |
| Driver PostgreSQL      | psycopg2-binary 2.9.x     | Conexao de alta performance com o banco   |
| Configuracao           | python-dotenv 1.x         | Gerenciamento de variaveis de ambiente    |
| Testes                 | pytest 8.x                | Framework de testes unitarios             |

### Dependencias (requirements.txt)

```
mcp>=1.0.0
sqlparse>=0.5.0
psycopg2-binary>=2.9.9
python-dotenv>=1.0.0
pytest>=8.0.0
```

---

## 4. ARQUITETURA DO SISTEMA

### Fluxograma da Arquitetura

```
+-------------------+       +------------------------------------------+
|                   |       |          MCP RELATIONAL DB BRIDGE        |
|   CLIENTE MCP     |       |                                          |
|   (Cursor,        |       |  +--------+    +------------------+      |
|    Claude Code,   | MCP   |  | main.py|--->| tools/schemas.py |      |
|    LLM qualquer)  |<----->|  |        |    +--------+---------+      |
|                   | stdio |  +--------+             |                |
+-------------------+       |                         |                |
                             |    +--------------------+                |
                             |    |                    |                |
                             |    v                    v                |
                             |  +-----------+    +------------+         |
                             |  | ast_valid |    | connection |         |
                             |  | ator.py   |    | .py        |         |
                             |  |           |    |            |         |
                             |  | 1. Parse  |    | 1. Executa |         |
                             |  | 2. Valida |    | SQL        |         |
                             |  | 3. Sanit. |    | 2. Retorna |         |
                             |  +-----------+    | resultados |         |
                             |                   +-----+------+         |
                             +------------------------------------------+
                                                       |
                                                       v
                                          +------------------------+
                                          |   PostgreSQL / Neon DB  |
                                          |   (somente leitura)     |
                                          +------------------------+
```

### Fluxo de Execucao Detalhado

```
1. Agente IA envia comando MCP "execute_readonly_query"
2. main.py recebe a string SQL
3. schemas.py chama ast_validator.validate_and_sanitize_sql()
   |
   +-- 3a. sqlparse.parse(sql) converte string em AST
   +-- 3b. Verifica get_type() == 'SELECT'
   +-- 3c. Varredura recursiva de tokens: DDL/DML/DCL?
   +-- 3d. Verifica presenca de LIMIT
   +-- 3e. Injeta LIMIT 100 se ausente
   |
4. schemas.py chama connection.execute_query(sql_sanitizada)
   |
   +-- 4a. Abre conexao com PostgreSQL via DATABASE_URL
   +-- 4b. Executa a query validada
   +-- 4c. Formata resultado como tabela
   +-- 4d. Fecha conexao
   |
5. Retorna resultado formatado para o agente IA
```

### Estrutura de Diretorios

```
/
├── .gitignore                          Arquivos ignorados pelo Git
├── requirements.txt                    Dependencias do projeto
├── README.md                           Documentacao completa
├── src/
│   ├── __init__.py
│   ├── main.py                         Ponto de entrada do servidor MCP
│   ├── guardrails/
│   │   ├── __init__.py
│   │   └── ast_validator.py            Validador AST (nucleo de seguranca)
│   ├── database/
│   │   ├── __init__.py
│   │   └── connection.py               Conexao com PostgreSQL
│   └── tools/
│       ├── __init__.py
│       └── schemas.py                  Definicao das ferramentas MCP
└── tests/
    ├── __init__.py
    └── test_guardrails.py              Testes unitarios (26 cenarios)
```

---

## 5. CAMADA DE SEGURANCA (AST GUARDRAILS)

### Funcionamento do Validador Sintatico

O modulo `src/guardrails/ast_validator.py` implementa tres camadas de protecao:

#### 5.1. Validacao de Tipo de Comando
A string SQL e parseada pelo `sqlparse` e convertida em uma arvore sintatica. O metodo `get_type()` retorna o tipo do comando (SELECT, INSERT, DROP, etc.). Apenas comandos do tipo SELECT ou UNKNOWN (para consultas complexas como CTEs) passam desta etapa.

#### 5.2. Varredura Profunda de Tokens
Uma funcao recursiva percorre **todos** os tokens da arvore sintatica, incluindo subconsultas, CTEs e expressoes aninhadas, em busca de palavras-chave proibidas:

- **DML proibido:** DELETE, INSERT, UPDATE, REPLACE, MERGE, CALL, EXEC, EXECUTE
- **DDL proibido:** DROP, ALTER, TRUNCATE, CREATE, REVOKE, GRANT
- **DCL proibido:** GRANT, REVOKE (reforcado)

A deteccao utiliza a hierarquia de tipos do `sqlparse` (`token.ttype in Keyword`) para identificar corretamente comandos mesmo quando escritos em CASE variado ou aninhados em subqueries.

#### 5.3. Controle de Paginacao (Anti-DOS)
O validador verifica se a clausula LIMIT esta presente em qualquer nivel da AST. Se ausente, injeta automaticamente `LIMIT 100` ao final da consulta. Isso evita que a IA execute `SELECT *` em tabelas com bilhoes de linhas.

#### 5.4. Protecao contra Multi-Statements
Se `sqlparse.parse()` retornar mais de um statement (ex: `SELECT 1; DROP TABLE users;`), toda a consulta e rejeitada.

### Exemplos de Comportamento

| Entrada                                          | Resultado                    | Justificativa                    |
|--------------------------------------------------|------------------------------|----------------------------------|
| `SELECT id, name FROM users LIMIT 10`            | Aprovado                     | Leitura controlada               |
| `SELECT * FROM logs`                             | Injetado: `LIMIT 100`        | Falta limite de linhas           |
| `DROP TABLE users`                               | Rejeitado: ValueError        | DDL destrutivo                   |
| `DELETE FROM organizations`                      | Rejeitado: ValueError        | DML destrutivo                   |
| `INSERT INTO users VALUES (1, 'a')`              | Rejeitado: ValueError        | Mutacao de dados                 |
| `SELECT * FROM users; DROP TABLE users;`         | Rejeitado: ValueError        | Multi-statement                  |
| `WITH cte AS (DELETE FROM users) SELECT * FROM cte` | Rejeitado: ValueError     | DML dentro de CTE                |
| `GRANT ALL PRIVILEGES ON users TO public`        | Rejeitado: ValueError        | Modificacao de privilegios       |
| `''` (vazio)                                     | Rejeitado: ValueError        | Query vazia                      |

---

## 6. FERRAMENTAS MCP

O servidor expoe duas ferramentas para o cliente MCP:

### 6.1. get_database_schema

Retorna a estrutura completa do banco de dados (esquema publico).

- **Entrada:** Nenhuma
- **Processamento:** Executa query no `information_schema.columns` filtrando por `table_schema = 'public'`
- **Saida:** Listagem formatada com nome da tabela, colunas, tipos de dados e restricoes de nulo

### 6.2. execute_readonly_query

Executa uma consulta SQL de leitura apos validacao AST.

| Parametro   | Tipo   | Obrigatorio | Descricao                    |
|-------------|--------|-------------|------------------------------|
| `sql_query` | string | Sim         | Consulta SQL SELECT a executar |

- **Processamento:**
  1. Valida a query com `validate_and_sanitize_sql()`
  2. Executa a query sanitizada no PostgreSQL
  3. Formata o resultado como tabela ASCII
- **Saida:** Tabela formatada com cabecalhos, dados e total de linhas

---

## 7. INSTALACAO E CONFIGURACAO

### 7.1. Clonar o Repositorio

```bash
git clone https://github.com/L-A-Leandro/mcp-relational-db-bridge.git
cd mcp-relational-db-bridge
```

### 7.2. Criar Ambiente Virtual

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Linux / macOS
python3 -m venv venv
source venv/bin/activate
```

### 7.3. Instalar Dependencias

```bash
pip install -r requirements.txt
```

### 7.4. Configurar Variavel de Ambiente

Crie um arquivo `.env` na raiz do projeto:

```env
DATABASE_URL=postgresql://usuario:senha@host:5432/nomedobanco?sslmode=require
```

**Exemplo para Neon DB:**

```env
DATABASE_URL=postgresql://usuario:senha@ep-exemplo-123456.us-east-2.aws.neon.tech/nomedobanco?sslmode=require
```

### 7.5. Verificar Instalacao

```bash
python -c "from src.guardrails.ast_validator import validate_and_sanitize_sql; print('OK:', validate_and_sanitize_sql('SELECT 1'))"
```

Saida esperada: `OK: SELECT 1 LIMIT 100`

---

## 8. MANUAL DO USUARIO

### 8.1. Iniciar o Servidor

```bash
python src/main.py
```

O servidor aguardará conexoes MCP via stdio. Nenhuma mensagem de inicializacao sera exibida, pois o protocolo MCP utiliza transporte stdio silencioso.

### 8.2. Integracao com Cursor

1. Abra as configuracoes do Cursor (`Cursor Settings > MCP Servers`)
2. Clique em "Add New MCP Server"
3. Configure:

```json
{
  "mcpServers": {
    "mcp-relational-db-bridge": {
      "command": "python",
      "args": ["caminho/para/src/main.py"],
      "env": {
        "DATABASE_URL": "postgresql://usuario:senha@host:5432/nomedobanco"
      }
    }
  }
}
```

4. Salve e reinicie o Cursor

### 8.3. Integracao com Claude Code

Adicione ao arquivo de configuracao do Claude Code (`~/.claude.json` ou `claude.json` local):

```json
{
  "mcpServers": {
    "mcp-relational-db-bridge": {
      "command": "python",
      "args": ["caminho/para/src/main.py"],
      "env": {
        "DATABASE_URL": "postgresql://usuario:senha@host:5432/nomedobanco"
      }
    }
  }
}
```

### 8.4. Testar a Integracao

No chat da ferramenta de IA conectada, pergunte:

- "Quais tabelas existem no banco de dados?"
- "Mostre os primeiros 10 registros da tabela clientes"
- "Qual e a media de vendas por mes?"

### 8.5. Boas Praticas de Seguranca

1. **Usuario de banco dedicado:** Crie um usuario PostgreSQL exclusivo para este servidor com permissao SOMENTE de SELECT nas tabelas-alvo
2. **Cofre de credenciais:** Utilize AWS Secrets Manager, HashiCorp Vault ou similar para armazenar a DATABASE_URL em producao
3. **Rede isolada:** Configure grupos de seguranca para permitir conexao apenas de IPs autorizados ao banco
4. **Nunca versionar o .env:** O arquivo `.env` ja esta incluido no `.gitignore`

---

## 9. TESTES

### 9.1. Executar Testes

```bash
# Ativar ambiente virtual primeiro
pytest tests/ -v
```

### 9.2. Cobertura de Testes (26 cenarios)

| Categoria                     | Cenarios | Descricao                              |
|-------------------------------|----------|----------------------------------------|
| Consultas validas             | 3        | SELECT com LIMIT, joins, UNION, CTE    |
| Injecao de LIMIT              | 2        | SELECT sem LIMIT, com/sem ponto e virgula |
| Bloqueio DDL                  | 4        | DROP, ALTER, TRUNCATE, CREATE          |
| Bloqueio DML                  | 5        | DELETE, INSERT, UPDATE, REPLACE, MERGE |
| Bloqueio DCL                  | 1        | GRANT                                  |
| Bloqueio de procedimentos     | 2        | CALL, EXEC                             |
| Multi-statements              | 2        | Duas queries no mesmo comando          |
| Subqueries maliciosas         | 2        | DML em CTE e WHERE                     |
| Case insensitive              | 1        | Maiusculo/minusculo indiferente        |
| Casos limite                  | 3        | Query vazia, whitespace, comentario    |
| **Total**                     | **26**   |                                        |

### 9.3. Exemplo de Saida dos Testes

```
tests/test_guardrails.py::TestGuardrailsValidator::test_select_with_limit_passes PASSED
tests/test_guardrails.py::TestGuardrailsValidator::test_select_without_limit_injects_default PASSED
tests/test_guardrails.py::TestGuardrailsValidator::test_drop_table_raises_error PASSED
tests/test_guardrails.py::TestGuardrailsValidator::test_multi_statement_injection_blocked PASSED
...
26 passed in 0.11s
```

---

## 10. DETALHAMENTO DOS MODULOS

### 10.1. src/guardrails/ast_validator.py

Nucleo do sistema de seguranca. Contem a funcao principal `validate_and_sanitize_sql(sql: str) -> str` que implementa o pipeline completo de validacao:

- `_iter_tokens(token)`: Gerador recursivo que percorre todos os nos da AST, incluindo grupos aninhados
- `_contains_forbidden(statement)`: Varredura de tokens em busca de DML, DDL e DCL proibidos
- `_has_limit(statement)`: Verifica presenca da clausula LIMIT
- `validate_and_sanitize_sql(sql)`: Funcao principal que coordena as validacoes

### 10.2. src/database/connection.py

Gerenciador de conexao com o banco PostgreSQL:

- `get_connection()`: Le a DATABASE_URL do ambiente e estabelece conexao
- `execute_query(sql)`: Executa SQL com cursor seguro (RealDictCursor) e garante fechamento da conexao com try/finally

### 10.3. src/tools/schemas.py

Definicao das ferramentas MCP e seus handlers:

- `SCHEMA_QUERY`: Consulta ao information_schema para obter estrutura do banco
- `GET_DATABASE_SCHEMA_TOOL` / `EXECUTE_READONLY_QUERY_TOOL`: Especificacoes das ferramentas
- `handle_get_database_schema()`: Handler que executa e formata o schema
- `handle_execute_readonly_query()`: Handler que valida, executa e formata a consulta
- `format_results()`: Formatador de resultados em tabela ASCII

### 10.4. src/main.py

Ponto de entrada do servidor MCP:

- Carrega variaveis de ambiente com `dotenv`
- Inicializa servidor MCP com nome "mcp-relational-db-bridge"
- Registra as ferramentas `list_tools()` e `call_tool()`
- Executa o transporte stdio

---

## 11. SOLUCAO DE PROBLEMAS

| Problema                    | Causa Provavel               | Solucao                                    |
|-----------------------------|-------------------------------|--------------------------------------------|
| `DATABASE_URL not set`      | .env nao configurado         | Criar arquivo .env ou exportar variavel    |
| `FATAL: no pg_hba.conf`     | IP nao autorizado            | Configurar firewall do banco               |
| `SSL connection required`   | sslmode ausente              | Adicionar `?sslmode=require` na URL        |
| `Multi-statement detected`  | Query com multiplos comandos | Usar apenas um comando por vez             |
| `Only SELECT permitted`     | Comando DDL/DML detectado    | Revisar a SQL gerada pela IA               |

---

## 12. LICENCA

Distribuido sob licenca MIT. Veja o arquivo `LICENSE` para detalhes.

---

## 13. AUTOR

**L. A. Leandro**  
Sao Jose dos Campos - SP  
2026
