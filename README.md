# api-native-clicks

## Transformando o banco de dados sqlite3 em sql 

O arquivo app.py usa a dependência do psycopg2
```pip install psycopg2-binary```

Na pasta do arquivo no terminal digite:
```sqlite3 seu_banco.sqlite3 .dump > backup_para_postgres.sql```

Após isso o banco de dados vai ser transformado em sql é necessário abrir o arquivo e apagar duas linhas Pragma e BEGIN TRANSACTION;
Depois disso, coloquei o banco de dados manualmente no pgAdmin4
Nos meus testes eu exclui o banco e fiz outro com todas as colunas mas também é possivel adicionar apenas as colunas que faltam

### Comando do sql para excluir a tabela e criar outra com as colunas necessárias e mesmo nome

```DROP TABLE IF EXISTS contador_links;```

```
CREATE TABLE contador_links (
    id SERIAL PRIMARY KEY,
    url TEXT NOT NULL,
    url_origem TEXT,
    alt_text TEXT,
    data_hora TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```
## Criar a tabela dos dominios

```
CREATE TABLE dominios_autorizados (
    id SERIAL PRIMARY KEY,
    dominio VARCHAR(255) UNIQUE NOT NULL, -- Ex: 'meusite.com.br'
    ativo BOOLEAN DEFAULT TRUE
);
```

## Adicionar dominio na tabela 
```
INSERT INTO dominios_autorizados (dominio) VALUES ('dominio.com');
```
