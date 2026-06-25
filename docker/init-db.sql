-- init-db.sql
-- Executado automaticamente pelo PostgreSQL na primeira inicialização do container
-- Cria extensões úteis e configura o banco para o projeto de métricas de QA

-- Extensão para geração de UUIDs (útil para IDs alternativos e auditoria)
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Extensão para funções estatísticas avançadas (percentis, correlações)
CREATE EXTENSION IF NOT EXISTS "tablefunc";

-- Configura timezone do banco para UTC (consistência com todos os timestamps)
ALTER DATABASE qa_metrics SET timezone TO 'UTC';

-- Log de inicialização para confirmar que o script rodou com sucesso
DO $$
BEGIN
    RAISE NOTICE 'Banco qa_metrics inicializado com sucesso em %', NOW();
    RAISE NOTICE 'Extensões ativas: uuid-ossp, tablefunc';
    RAISE NOTICE 'Timezone configurado para: UTC';
END $$;
