# 📦 Stacks Docker Swarm para Produção

Este diretório contém os arquivos de configuração (stacks) para deploy dos serviços no cluster Docker Swarm.

## 📋 Arquivos

- `traefik-stack.yml` - Reverse proxy com alta disponibilidade
- `portainer-stack.yml` - Interface de gerenciamento do cluster
- `n8n-stack.yml` - Plataforma de automação
- `observability-stack.yml` - Stack completa de observabilidade (Prometheus, Grafana, Loki, Promtail)
- `prometheus.yml` - Configuração do Prometheus
- `promtail-config.yml` - Configuração do Promtail para coleta de logs

## 🚀 Como Usar

### 1. Preparar o Cluster

```bash
# No manager01 (leader)
# Criar rede overlay
docker network create --driver overlay --attachable cluster-network

# Adicionar labels aos nodes (opcional, mas recomendado)
docker node update --label-add role=manager manager01
docker node update --label-add role=manager manager02
docker node update --label-add role=manager manager03
docker node update --label-add role=worker worker01
```

### 2. Configurar Variáveis de Ambiente

Antes de fazer o deploy, edite os arquivos `.yml` e substitua:
- `seu-email@exemplo.com` - Seu email para Let's Encrypt
- `seu-dominio.com` - Seus domínios reais
- Senhas padrão (use variáveis de ambiente ou secrets do Docker)

### 3. Deploy dos Serviços

**Ordem recomendada:**

1. **Traefik** (deve ser o primeiro):
```bash
docker stack deploy -c traefik-stack.yml traefik
```

2. **Portainer**:
```bash
docker stack deploy -c portainer-stack.yml portainer
```

3. **Preparar banco de dados para n8n** (se usar PostgreSQL):
```bash
ssh root@<IP_DB01>
docker exec -it postgres psql -U postgres -c "CREATE DATABASE n8n;"
docker exec -it postgres psql -U postgres -c "CREATE USER n8n WITH PASSWORD 'senha-segura';"
docker exec -it postgres psql -U postgres -c "GRANT ALL PRIVILEGES ON DATABASE n8n TO n8n;"
```

4. **n8n**:
```bash
# Configure as variáveis de ambiente antes
export N8N_PASSWORD="sua-senha-segura"
export N8N_DB_PASSWORD="senha-do-banco"
docker stack deploy -c n8n-stack.yml n8n
```

5. **Observabilidade**:
```bash
# Copiar arquivos de configuração para o mesmo diretório
cp prometheus.yml observability/
cp promtail-config.yml observability/
cd observability
docker stack deploy -c observability-stack.yml observability
```

### 4. Verificar Deploy

```bash
# Ver todos os serviços
docker service ls

# Ver status de um serviço específico
docker service ps traefik
docker service ps portainer
docker service ps n8n
docker service ps prometheus
docker service ps grafana

# Ver logs
docker service logs -f traefik
```

## 🔧 Personalização

### Usar Docker Secrets (Recomendado para Produção)

Para senhas e tokens, use Docker Secrets:

```bash
# Criar secrets
echo "sua-senha-segura" | docker secret create n8n_password -
echo "senha-do-banco" | docker secret create n8n_db_password -

# Atualizar n8n-stack.yml para usar secrets:
environment:
  - N8N_BASIC_AUTH_PASSWORD_FILE=/run/secrets/n8n_password
secrets:
  - n8n_password
  - n8n_db_password
secrets:
  n8n_password:
    external: true
  n8n_db_password:
    external: true
```

### Ajustar Recursos

Edite as seções `resources` nos arquivos `.yml` conforme necessário:

```yaml
resources:
  limits:
    cpus: '2'      # Ajustar conforme necessário
    memory: 2G     # Ajustar conforme necessário
  reservations:
    cpus: '1'
    memory: 1G
```

### Adicionar Mais Replicas

Para alta disponibilidade, aumente o número de replicas:

```yaml
deploy:
  replicas: 2  # Aumentar para 2 ou mais
```

## 📝 Notas Importantes

1. **DNS**: Configure os registros DNS apontando para o IP do Traefik antes do deploy
2. **Firewall**: Certifique-se de que as portas 80, 443 e 8080 estão abertas
3. **Volumes**: Os volumes são criados automaticamente. Para migrar dados antigos, veja o guia principal
4. **Backup**: Configure backups regulares dos volumes

## 🆘 Troubleshooting

### Serviço não inicia
```bash
docker service ps <service-name> --no-trunc
docker service logs <service-name>
```

### Problemas de rede
```bash
docker network inspect cluster-network
```

### Ver uso de recursos
```bash
docker stats
docker node ps
```
