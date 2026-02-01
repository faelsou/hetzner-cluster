#!/bin/bash

# Script para deploy dos serviços no cluster Docker Swarm
# Uso: ./deploy.sh [traefik|portainer|n8n|observability|all]

set -e

STACKS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NETWORK_NAME="cluster-network"

# Cores para output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Função para imprimir mensagens
info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Verificar se está no manager leader
check_swarm() {
    if ! docker info | grep -q "Swarm: active"; then
        error "Docker Swarm não está ativo neste node!"
        exit 1
    fi
    
    if ! docker info | grep -q "Is Manager: true"; then
        error "Este node não é um manager!"
        exit 1
    fi
    
    info "Docker Swarm está ativo e este é um manager node"
}

# Criar rede overlay se não existir
create_network() {
    if ! docker network ls | grep -q "$NETWORK_NAME"; then
        info "Criando rede overlay $NETWORK_NAME..."
        docker network create --driver overlay --attachable "$NETWORK_NAME"
        info "Rede $NETWORK_NAME criada com sucesso"
    else
        info "Rede $NETWORK_NAME já existe"
    fi
}

# Deploy do Traefik
deploy_traefik() {
    info "Fazendo deploy do Traefik..."
    
    # Verificar se precisa substituir email
    if grep -q "seu-email@exemplo.com" "$STACKS_DIR/traefik-stack.yml"; then
        warn "ATENÇÃO: Configure o email do Let's Encrypt em traefik-stack.yml antes do deploy!"
        read -p "Deseja continuar mesmo assim? (s/N): " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Ss]$ ]]; then
            error "Deploy cancelado"
            exit 1
        fi
    fi
    
    docker stack deploy -c "$STACKS_DIR/traefik-stack.yml" traefik
    info "Traefik deployado. Aguardando inicialização..."
    sleep 5
    docker service ls | grep traefik
}

# Deploy do Portainer
deploy_portainer() {
    info "Fazendo deploy do Portainer..."
    docker stack deploy -c "$STACKS_DIR/portainer-stack.yml" portainer
    info "Portainer deployado. Aguardando inicialização..."
    sleep 5
    docker service ls | grep portainer
}

# Deploy do n8n
deploy_n8n() {
    info "Fazendo deploy do n8n..."
    
    warn "Certifique-se de que o banco de dados n8n foi criado no PostgreSQL!"
    warn "Execute no db01:"
    echo "  docker exec -it postgres psql -U postgres -c \"CREATE DATABASE n8n;\""
    echo "  docker exec -it postgres psql -U postgres -c \"CREATE USER n8n WITH PASSWORD 'senha-segura';\""
    echo "  docker exec -it postgres psql -U postgres -c \"GRANT ALL PRIVILEGES ON DATABASE n8n TO n8n;\""
    
    read -p "O banco de dados está pronto? (s/N): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Ss]$ ]]; then
        error "Deploy cancelado. Prepare o banco de dados primeiro."
        exit 1
    fi
    
    docker stack deploy -c "$STACKS_DIR/n8n-stack.yml" n8n
    info "n8n deployado. Aguardando inicialização..."
    sleep 5
    docker service ls | grep n8n
}

# Deploy da Observabilidade
deploy_observability() {
    info "Fazendo deploy da stack de Observabilidade..."
    
    # Verificar se os arquivos de configuração existem
    if [ ! -f "$STACKS_DIR/prometheus.yml" ] || [ ! -f "$STACKS_DIR/promtail-config.yml" ]; then
        error "Arquivos prometheus.yml e/ou promtail-config.yml não encontrados!"
        exit 1
    fi
    
    # Criar diretório temporário com os arquivos necessários
    TEMP_DIR=$(mktemp -d)
    cp "$STACKS_DIR/observability-stack.yml" "$TEMP_DIR/"
    cp "$STACKS_DIR/prometheus.yml" "$TEMP_DIR/"
    cp "$STACKS_DIR/promtail-config.yml" "$TEMP_DIR/"
    
    cd "$TEMP_DIR"
    docker stack deploy -c observability-stack.yml observability
    cd - > /dev/null
    
    rm -rf "$TEMP_DIR"
    
    info "Stack de Observabilidade deployada. Aguardando inicialização..."
    sleep 5
    docker service ls | grep -E "(prometheus|grafana|loki|promtail)"
}

# Deploy de tudo
deploy_all() {
    info "Fazendo deploy de todos os serviços..."
    
    create_network
    deploy_traefik
    sleep 3
    deploy_portainer
    sleep 3
    deploy_n8n
    sleep 3
    deploy_observability
    
    info "Todos os serviços foram deployados!"
    info "Verifique o status com: docker service ls"
}

# Menu principal
case "${1:-}" in
    traefik)
        check_swarm
        create_network
        deploy_traefik
        ;;
    portainer)
        check_swarm
        create_network
        deploy_portainer
        ;;
    n8n)
        check_swarm
        create_network
        deploy_n8n
        ;;
    observability)
        check_swarm
        create_network
        deploy_observability
        ;;
    all)
        check_swarm
        deploy_all
        ;;
    *)
        echo "Uso: $0 [traefik|portainer|n8n|observability|all]"
        echo ""
        echo "Opções:"
        echo "  traefik       - Deploy apenas do Traefik"
        echo "  portainer     - Deploy apenas do Portainer"
        echo "  n8n           - Deploy apenas do n8n"
        echo "  observability - Deploy da stack de observabilidade"
        echo "  all           - Deploy de todos os serviços (ordem recomendada)"
        exit 1
        ;;
esac

info "Deploy concluído!"
