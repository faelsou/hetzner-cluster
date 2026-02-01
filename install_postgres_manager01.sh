#!/bin/bash
# Script para instalar PostgreSQL no manager01
# O banco não precisa estar no Docker Swarm, apenas acessível

set -e

MANAGER01_IP="167.235.76.26"
POSTGRES_PASSWORD="061603F@tim@"
POSTGRES_USER="postgres"
POSTGRES_DB="appdb"

echo "=========================================="
echo "🗄️  INSTALANDO POSTGRESQL NO MANAGER01"
echo "=========================================="
echo ""

# Verificar se Docker está instalado
echo "📦 Verificando Docker..."
ssh root@${MANAGER01_IP} "command -v docker >/dev/null 2>&1 || { echo 'Docker não encontrado. Instalando...'; apt-get update && apt-get install -y docker.io docker-compose && systemctl enable docker && systemctl start docker; }"

# Criar estrutura de diretórios
echo "📁 Criando estrutura de diretórios..."
ssh root@${MANAGER01_IP} "mkdir -p /opt/database/data && chmod 755 /opt/database"

# Criar docker-compose.yml
echo "📝 Criando docker-compose.yml..."
ssh root@${MANAGER01_IP} "cat > /opt/database/docker-compose.yml <<'EOF'
version: '3.8'
services:
  postgres:
    image: postgres:15-alpine
    container_name: postgres
    restart: unless-stopped
    environment:
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: ${POSTGRES_DB}
      POSTGRES_INITDB_ARGS: \"--encoding=UTF8 --locale=pt_BR.UTF-8\"
    volumes:
      - /opt/database/data:/var/lib/postgresql/data
    ports:
      - \"0.0.0.0:5432:5432\"  # Acessível de todos os IPs do cluster
    healthcheck:
      test: [\"CMD-SHELL\", \"pg_isready -U ${POSTGRES_USER}\"]
      interval: 10s
      timeout: 5s
      retries: 5
    networks:
      - default
EOF
"

# Iniciar PostgreSQL
echo "🚀 Iniciando PostgreSQL..."
ssh root@${MANAGER01_IP} "cd /opt/database && docker compose up -d"

# Aguardar PostgreSQL estar pronto
echo "⏳ Aguardando PostgreSQL estar pronto..."
sleep 5

# Verificar status
echo "✅ Verificando status..."
ssh root@${MANAGER01_IP} "docker ps | grep postgres || echo 'PostgreSQL não está rodando'"

# Testar conexão
echo "🔍 Testando conexão..."
ssh root@${MANAGER01_IP} "docker exec postgres pg_isready -U ${POSTGRES_USER}"

echo ""
echo "=========================================="
echo "✅ POSTGRESQL INSTALADO COM SUCESSO!"
echo "=========================================="
echo ""
echo "📋 Informações de Conexão:"
echo "   Host: ${MANAGER01_IP}"
echo "   Porta: 5432"
echo "   Usuário: ${POSTGRES_USER}"
echo "   Senha: ${POSTGRES_PASSWORD}"
echo "   Database: ${POSTGRES_DB}"
echo ""
echo "🔗 Conectar via psql:"
echo "   psql -h ${MANAGER01_IP} -U ${POSTGRES_USER} -d ${POSTGRES_DB}"
echo ""
echo "📝 Comandos úteis:"
echo "   # Ver logs:"
echo "   ssh root@${MANAGER01_IP} 'cd /opt/database && docker compose logs'"
echo ""
echo "   # Reiniciar:"
echo "   ssh root@${MANAGER01_IP} 'cd /opt/database && docker compose restart'"
echo ""
echo "   # Backup:"
echo "   ssh root@${MANAGER01_IP} 'docker exec postgres pg_dump -U ${POSTGRES_USER} ${POSTGRES_DB} > backup_\$(date +%Y%m%d).sql'"
echo ""
echo "⚠️  IMPORTANTE: Configure firewall para restringir acesso apenas aos IPs do cluster!"
