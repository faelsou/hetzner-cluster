# 🚀 Guia de Distribuição de Serviços para Produção

Este documento descreve como distribuir os serviços que atualmente rodam no `manager01` para o novo cluster de forma adequada para produção.

## 📊 Estrutura do Cluster

- **3 Managers**: 
  - manager01 (CPX32 - existente)
  - manager02 (CX23 - 2 vCPU, 4GB RAM)
  - manager03 (CX23 - 2 vCPU, 4GB RAM)
- **1 Worker**: 
  - worker01 (CX33 - 4 vCPU, 8GB RAM)
- **1 Database**: 
  - db01 (CX33 - 4 vCPU, 8GB RAM) - PostgreSQL

## 🎯 Estratégia de Distribuição Recomendada

### 1. **Traefik** (Reverse Proxy)
**Onde rodar**: Managers (alta disponibilidade)
**Replicas**: 3 (um em cada manager)
**Razão**: Crítico para o funcionamento de todos os serviços. Precisa estar sempre disponível.

### 2. **Portainer** (Gerenciamento)
**Onde rodar**: Managers
**Replicas**: 1-2 (pode rodar em 2 managers para HA)
**Razão**: Ferramenta de gerenciamento, não precisa de muitos recursos.

### 3. **n8n** (Automação)
**Onde rodar**: Worker
**Replicas**: 1-2 (dependendo do volume de trabalho)
**Razão**: Pode consumir recursos significativos. Melhor isolar no worker.

### 4. **Observabilidade** (Prometheus/Grafana/Loki)
**Onde rodar**: Worker
**Replicas**: 1 de cada componente
**Razão**: Coleta de métricas pode ser intensiva. Worker tem mais recursos.

## 📝 Configuração dos Serviços

### Passo 1: Criar Labels nos Nodes

Primeiro, vamos marcar os nodes com labels para facilitar o controle:

```bash
# No manager01 (leader)
docker node update --label-add role=manager manager01
docker node update --label-add role=manager manager02
docker node update --label-add role=manager manager03
docker node update --label-add role=worker worker01
docker node update --label-add role=database db01
```

### Passo 2: Criar Rede Overlay

```bash
docker network create --driver overlay --attachable cluster-network
```

## 🔧 Configurações por Serviço

### 1. Traefik (Alta Disponibilidade nos Managers)

Crie o arquivo `traefik-stack.yml`:

```yaml
version: '3.8'

services:
  traefik:
    image: traefik:v2.11
    command:
      - "--api.insecure=true"
      - "--providers.docker.swarmmode=true"
      - "--providers.docker.exposedbydefault=false"
      - "--entrypoints.web.address=:80"
      - "--entrypoints.websecure.address=:443"
      - "--certificatesresolvers.letsencrypt.acme.tlschallenge=true"
      - "--certificatesresolvers.letsencrypt.acme.email=seu-email@exemplo.com"
      - "--certificatesresolvers.letsencrypt.acme.storage=/letsencrypt/acme.json"
    ports:
      - "80:80"
      - "443:443"
      - "8080:8080"  # Dashboard
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - traefik-letsencrypt:/letsencrypt
    networks:
      - cluster-network
    deploy:
      mode: global  # Roda em todos os managers
      placement:
        constraints:
          - node.role == manager
      update_config:
        parallelism: 1
        delay: 10s
      restart_policy:
        condition: on-failure
        delay: 5s
        max_attempts: 3
      labels:
        - "traefik.enable=true"
        - "traefik.http.routers.traefik.rule=Host(`traefik.seu-dominio.com`)"
        - "traefik.http.routers.traefik.entrypoints=websecure"
        - "traefik.http.routers.traefik.tls.certresolver=letsencrypt"

volumes:
  traefik-letsencrypt:
    driver: local

networks:
  cluster-network:
    external: true
```

**Deploy:**
```bash
docker stack deploy -c traefik-stack.yml traefik
```

### 2. Portainer (Managers)

Crie o arquivo `portainer-stack.yml`:

```yaml
version: '3.8'

services:
  portainer:
    image: portainer/portainer-ce:latest
    command: -H unix:///var/run/docker.sock
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - portainer-data:/data
    networks:
      - cluster-network
    deploy:
      replicas: 1
      placement:
        constraints:
          - node.role == manager
      update_config:
        parallelism: 1
        delay: 10s
      restart_policy:
        condition: on-failure
      labels:
        - "traefik.enable=true"
        - "traefik.http.routers.portainer.rule=Host(`portainer.seu-dominio.com`)"
        - "traefik.http.routers.portainer.entrypoints=websecure"
        - "traefik.http.routers.portainer.tls.certresolver=letsencrypt"
        - "traefik.http.services.portainer.loadbalancer.server.port=9000"

volumes:
  portainer-data:
    driver: local

networks:
  cluster-network:
    external: true
```

**Deploy:**
```bash
docker stack deploy -c portainer-stack.yml portainer
```

### 3. n8n (Worker)

Crie o arquivo `n8n-stack.yml`:

```yaml
version: '3.8'

services:
  n8n:
    image: n8nio/n8n:latest
    environment:
      - N8N_BASIC_AUTH_ACTIVE=true
      - N8N_BASIC_AUTH_USER=admin
      - N8N_BASIC_AUTH_PASSWORD=${N8N_PASSWORD:-mude-esta-senha}
      - N8N_HOST=n8n.seu-dominio.com
      - N8N_PROTOCOL=https
      - DB_TYPE=postgresdb
      - DB_POSTGRESDB_HOST=db01
      - DB_POSTGRESDB_PORT=5432
      - DB_POSTGRESDB_DATABASE=n8n
      - DB_POSTGRESDB_USER=n8n
      - DB_POSTGRESDB_PASSWORD=${N8N_DB_PASSWORD:-senha-segura}
    volumes:
      - n8n-data:/home/node/.n8n
    networks:
      - cluster-network
    deploy:
      replicas: 1
      placement:
        constraints:
          - node.role == worker
      resources:
        limits:
          cpus: '2'
          memory: 2G
        reservations:
          cpus: '1'
          memory: 1G
      update_config:
        parallelism: 1
        delay: 10s
      restart_policy:
        condition: on-failure
      labels:
        - "traefik.enable=true"
        - "traefik.http.routers.n8n.rule=Host(`n8n.seu-dominio.com`)"
        - "traefik.http.routers.n8n.entrypoints=websecure"
        - "traefik.http.routers.n8n.tls.certresolver=letsencrypt"
        - "traefik.http.services.n8n.loadbalancer.server.port=5678"

volumes:
  n8n-data:
    driver: local

networks:
  cluster-network:
    external: true
```

**Deploy:**
```bash
docker stack deploy -c n8n-stack.yml n8n
```

**Nota**: Antes de fazer o deploy, crie o banco de dados no PostgreSQL:
```bash
ssh root@<IP_DB01>
docker exec -it postgres psql -U postgres -c "CREATE DATABASE n8n;"
docker exec -it postgres psql -U postgres -c "CREATE USER n8n WITH PASSWORD 'senha-segura';"
docker exec -it postgres psql -U postgres -c "GRANT ALL PRIVILEGES ON DATABASE n8n TO n8n;"
```

### 4. Observabilidade (Prometheus + Grafana + Loki)

Crie o arquivo `observability-stack.yml`:

```yaml
version: '3.8'

services:
  prometheus:
    image: prom/prometheus:latest
    volumes:
      - prometheus-data:/prometheus
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
    command:
      - '--config.file=/etc/prometheus/prometheus.yml'
      - '--storage.tsdb.path=/prometheus'
    networks:
      - cluster-network
    deploy:
      replicas: 1
      placement:
        constraints:
          - node.role == worker
      resources:
        limits:
          cpus: '1'
          memory: 2G
        reservations:
          cpus: '0.5'
          memory: 1G
      restart_policy:
        condition: on-failure
      labels:
        - "traefik.enable=true"
        - "traefik.http.routers.prometheus.rule=Host(`prometheus.seu-dominio.com`)"
        - "traefik.http.routers.prometheus.entrypoints=websecure"
        - "traefik.http.routers.prometheus.tls.certresolver=letsencrypt"
        - "traefik.http.services.prometheus.loadbalancer.server.port=9090"

  grafana:
    image: grafana/grafana:latest
    environment:
      - GF_SECURITY_ADMIN_USER=admin
      - GF_SECURITY_ADMIN_PASSWORD=${GRAFANA_PASSWORD:-mude-esta-senha}
      - GF_SERVER_ROOT_URL=https://grafana.seu-dominio.com
    volumes:
      - grafana-data:/var/lib/grafana
    networks:
      - cluster-network
    deploy:
      replicas: 1
      placement:
        constraints:
          - node.role == worker
      resources:
        limits:
          cpus: '1'
          memory: 1G
        reservations:
          cpus: '0.5'
          memory: 512M
      restart_policy:
        condition: on-failure
      labels:
        - "traefik.enable=true"
        - "traefik.http.routers.grafana.rule=Host(`grafana.seu-dominio.com`)"
        - "traefik.http.routers.grafana.entrypoints=websecure"
        - "traefik.http.routers.grafana.tls.certresolver=letsencrypt"
        - "traefik.http.services.grafana.loadbalancer.server.port=3000"

  loki:
    image: grafana/loki:latest
    command: -config.file=/etc/loki/local-config.yaml
    volumes:
      - loki-data:/loki
    networks:
      - cluster-network
    deploy:
      replicas: 1
      placement:
        constraints:
          - node.role == worker
      resources:
        limits:
          cpus: '0.5'
          memory: 512M
        reservations:
          cpus: '0.25'
          memory: 256M
      restart_policy:
        condition: on-failure

  promtail:
    image: grafana/promtail:latest
    command: -config.file=/etc/promtail/config.yml
    volumes:
      - /var/lib/docker/containers:/var/lib/docker/containers:ro
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - ./promtail-config.yml:/etc/promtail/config.yml:ro
    networks:
      - cluster-network
    deploy:
      mode: global  # Roda em todos os nodes para coletar logs
      restart_policy:
        condition: on-failure

volumes:
  prometheus-data:
    driver: local
  grafana-data:
    driver: local
  loki-data:
    driver: local

networks:
  cluster-network:
    external: true
```

**Deploy:**
```bash
docker stack deploy -c observability-stack.yml observability
```

## 📋 Checklist de Migração

### Antes de Migrar

- [ ] Fazer backup de todos os dados (volumes Docker)
- [ ] Documentar configurações atuais (variáveis de ambiente, portas, etc.)
- [ ] Verificar conectividade entre todos os nodes do cluster
- [ ] Configurar DNS para os novos domínios
- [ ] Preparar banco de dados para n8n (se usar PostgreSQL)

### Processo de Migração

1. **Criar rede overlay**:
   ```bash
   docker network create --driver overlay --attachable cluster-network
   ```

2. **Deploy do Traefik primeiro** (crítico):
   ```bash
   docker stack deploy -c traefik-stack.yml traefik
   ```

3. **Deploy do Portainer**:
   ```bash
   docker stack deploy -c portainer-stack.yml portainer
   ```

4. **Preparar banco de dados para n8n** (se necessário):
   ```bash
   ssh root@<IP_DB01>
   # Criar database e usuário conforme exemplo acima
   ```

5. **Deploy do n8n**:
   ```bash
   docker stack deploy -c n8n-stack.yml n8n
   ```

6. **Deploy da Observabilidade**:
   ```bash
   docker stack deploy -c observability-stack.yml observability
   ```

7. **Migrar dados** (volumes):
   ```bash
   # No manager01 antigo, fazer backup dos volumes
   docker run --rm -v volume-antigo:/data -v $(pwd):/backup alpine tar czf /backup/volume-backup.tar.gz /data
   
   # No novo cluster, restaurar
   docker run --rm -v volume-novo:/data -v $(pwd):/backup alpine tar xzf /backup/volume-backup.tar.gz -C /
   ```

### Após Migração

- [ ] Verificar se todos os serviços estão rodando: `docker service ls`
- [ ] Testar acesso a cada serviço via Traefik
- [ ] Verificar logs: `docker service logs <service-name>`
- [ ] Monitorar recursos: `docker stats`
- [ ] Configurar alertas no Grafana
- [ ] Desligar serviços antigos no manager01 (após confirmar funcionamento)

## 🔍 Comandos Úteis

### Verificar distribuição dos serviços:
```bash
docker service ps <service-name>
```

### Ver logs de um serviço:
```bash
docker service logs -f <service-name>
```

### Escalar um serviço:
```bash
docker service scale <service-name>=<replicas>
```

### Ver recursos utilizados:
```bash
docker stats
```

### Verificar constraints de um serviço:
```bash
docker service inspect <service-name> --pretty
```

## ⚠️ Considerações Importantes

1. **Volumes Persistentes**: Certifique-se de migrar os volumes do manager01 para o novo cluster antes de desligar os serviços antigos.

2. **DNS**: Configure os registros DNS apontando para o IP do Traefik (ou use um load balancer na frente).

3. **Segurança**: 
   - Altere todas as senhas padrão
   - Configure firewall adequadamente
   - Use HTTPS para todos os serviços

4. **Backup**: Configure backups regulares dos volumes e banco de dados.

5. **Monitoramento**: Configure alertas no Grafana para monitorar saúde dos serviços.

6. **Recursos**: Monitore o uso de recursos nos nodes. Se necessário, ajuste as constraints ou adicione mais workers.

## 📊 Distribuição Visual

```
┌─────────────────────────────────────────────────────────┐
│                    CLUSTER DOCKER SWARM                  │
├─────────────────────────────────────────────────────────┤
│                                                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │  manager01   │  │  manager02   │  │  manager03   │  │
│  │   (CPX32)    │  │   (CX23)     │  │   (CX23)     │  │
│  ├──────────────┤  ├──────────────┤  ├──────────────┤  │
│  │ ✓ Traefik    │  │ ✓ Traefik    │  │ ✓ Traefik    │  │
│  │ ✓ Portainer  │  │             │  │             │  │
│  └──────────────┘  └──────────────┘  └──────────────┘  │
│                                                           │
│  ┌──────────────┐  ┌──────────────┐                     │
│  │  worker01    │  │    db01      │                     │
│  │   (CX33)     │  │   (CX33)     │                     │
│  ├──────────────┤  ├──────────────┤                     │
│  │ ✓ n8n        │  │ ✓ PostgreSQL│                     │
│  │ ✓ Prometheus │  │             │                     │
│  │ ✓ Grafana    │  │             │                     │
│  │ ✓ Loki       │  │             │                     │
│  │ ✓ Promtail   │  │             │                     │
│  └──────────────┘  └──────────────┘                     │
│                                                           │
└─────────────────────────────────────────────────────────┘
```

## 🆘 Troubleshooting

### Serviço não inicia:
```bash
docker service ps <service-name> --no-trunc
docker service logs <service-name>
```

### Problemas de conectividade:
```bash
# Verificar rede overlay
docker network inspect cluster-network

# Testar conectividade entre containers
docker exec -it <container> ping <outro-container>
```

### Problemas de recursos:
```bash
# Ver uso de recursos por node
docker node ps
docker stats
```
