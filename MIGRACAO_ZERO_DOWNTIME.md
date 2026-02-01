# 🔄 Guia de Migração Zero-Downtime

Este guia descreve como migrar os serviços do `manager01` para o novo cluster **sem interrupção** da produção.

## 🎯 Estratégia Geral

A migração será feita de forma **gradual e paralela**:
1. ✅ Deploy dos novos serviços no cluster (sem desligar os antigos)
2. ✅ Testar cada serviço individualmente
3. ✅ Migrar tráfego gradualmente (DNS ou load balancer)
4. ✅ Validar funcionamento completo
5. ✅ Desligar serviços antigos apenas após confirmação

## 📋 Pré-requisitos

- [ ] Cluster Docker Swarm configurado e funcionando
- [ ] Todos os nodes conectados ao swarm
- [ ] Rede overlay criada
- [ ] Backup completo dos volumes e dados
- [ ] Acesso DNS ou capacidade de mudar configurações de roteamento

## 🔍 Fase 0: Inventário e Preparação

### 1. Identificar Serviços Atuais no manager01

```bash
# Conectar ao manager01
ssh root@167.235.76.26

# Listar containers rodando
docker ps --format "table {{.Names}}\t{{.Image}}\t{{.Ports}}\t{{.Status}}"

# Listar volumes
docker volume ls

# Verificar portas em uso
netstat -tulpn | grep LISTEN
# ou
ss -tulpn | grep LISTEN
```

### 2. Fazer Backup Completo

```bash
# No manager01, criar script de backup
cat > /root/backup_volumes.sh <<'EOF'
#!/bin/bash
BACKUP_DIR="/root/backups/$(date +%Y%m%d_%H%M%S)"
mkdir -p "$BACKUP_DIR"

echo "📦 Fazendo backup de volumes..."

# Listar volumes e fazer backup
for volume in $(docker volume ls -q); do
    echo "Backup do volume: $volume"
    docker run --rm \
        -v "$volume":/data:ro \
        -v "$BACKUP_DIR":/backup \
        alpine tar czf "/backup/${volume}.tar.gz" -C /data .
done

echo "✅ Backup concluído em: $BACKUP_DIR"
EOF

chmod +x /root/backup_volumes.sh
/root/backup_volumes.sh
```

### 3. Documentar Configurações Atuais

Crie um arquivo com todas as configurações:

```bash
# No manager01
cat > /root/configuracoes_atuais.txt <<'EOF'
# Traefik
- Porta: 80, 443, 8080
- Volumes: traefik-letsencrypt
- Configurações especiais: [anotar aqui]

# Portainer
- Porta: 9000
- Volumes: portainer-data
- Configurações: [anotar aqui]

# n8n
- Porta: 5678
- Volumes: n8n-data
- Variáveis de ambiente: [anotar aqui]
- Banco de dados: [anotar aqui]

# Observabilidade
- Prometheus: porta 9090
- Grafana: porta 3000
- Loki: porta 3100
- Volumes: [listar todos]
EOF
```

## 🚀 Fase 1: Preparar Infraestrutura no Novo Cluster

### 1. Criar Rede Overlay

```bash
# No manager01 (leader do swarm)
docker network create --driver overlay --attachable cluster-network
```

### 2. Adicionar Labels aos Nodes

```bash
docker node update --label-add role=manager manager01
docker node update --label-add role=manager manager02
docker node update --label-add role=manager manager03
docker node update --label-add role=worker worker01
```

## 🔄 Fase 2: Migração Gradual por Serviço

### Serviço 1: Traefik (Crítico - Fazer com Cuidado)

#### Estratégia: Deploy Paralelo com Portas Diferentes

**Passo 1: Deploy do Traefik no Cluster (porta alternativa)**

```bash
# Criar versão temporária do traefik-stack.yml com porta diferente
cat > /root/stack/stacks/traefik-stack-temp.yml <<'EOF'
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
      - "8080:80"    # Porta alternativa para teste
      - "8443:443"   # Porta alternativa para teste
      - "8081:8080"  # Dashboard em porta alternativa
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - traefik-letsencrypt-new:/letsencrypt
    networks:
      - cluster-network
    deploy:
      mode: global
      placement:
        constraints:
          - node.role == manager
      update_config:
        parallelism: 1
        delay: 10s
      restart_policy:
        condition: on-failure

volumes:
  traefik-letsencrypt-new:
    driver: local

networks:
  cluster-network:
    external: true
EOF

# Deploy
docker stack deploy -c /root/stack/stacks/traefik-stack-temp.yml traefik-new
```

**Passo 2: Testar Traefik Novo**

```bash
# Verificar se está rodando
docker service ls | grep traefik-new

# Testar acesso
curl -I http://<IP_MANAGER>:8080
curl -I https://<IP_MANAGER>:8443

# Verificar logs
docker service logs traefik-new
```

**Passo 3: Migrar Configurações e Certificados**

```bash
# Copiar certificados Let's Encrypt do Traefik antigo
# No manager01 antigo
docker run --rm \
    -v traefik-letsencrypt:/source:ro \
    -v $(pwd):/backup \
    alpine tar czf /backup/letsencrypt-backup.tar.gz -C /source .

# No novo cluster, restaurar
docker run --rm \
    -v traefik-letsencrypt-new:/target \
    -v $(pwd):/backup \
    alpine sh -c "cd /target && tar xzf /backup/letsencrypt-backup.tar.gz"
```

**Passo 4: Migração do Tráfego (DNS ou Load Balancer)**

**Opção A: Usando DNS (Recomendado - Zero Downtime)**

```bash
# 1. Configurar DNS secundário apontando para novo cluster
#    Exemplo: traefik-novo.seu-dominio.com -> IP do novo cluster

# 2. Testar novo endpoint
curl -I https://traefik-novo.seu-dominio.com

# 3. Mudar DNS principal gradualmente (TTL baixo)
#    traefik.seu-dominio.com -> IP do novo cluster

# 4. Monitorar por 24-48 horas

# 5. Desligar Traefik antigo apenas após confirmação
```

**Opção B: Usando Load Balancer (Se disponível)**

```bash
# Configurar load balancer para distribuir entre:
# - IP antigo (manager01): 80, 443
# - IP novo (manager02/03): 8080, 8443

# Gradualmente remover IP antigo do pool
```

**Passo 5: Atualizar Traefik para Portas Padrão**

Após validar que tudo funciona:

```bash
# Remover stack temporária
docker stack rm traefik-new

# Deploy com portas padrão (80, 443)
docker stack deploy -c /root/stack/stacks/traefik-stack.yml traefik

# Aguardar estabilização
sleep 30

# Verificar
docker service ls | grep traefik
```

**Passo 6: Desligar Traefik Antigo (Apenas após 48h de validação)**

```bash
# No manager01 antigo
# Parar container do Traefik
docker stop <container-traefik-antigo>
docker rm <container-traefik-antigo>

# OU se for docker-compose
cd /caminho/do/traefik
docker-compose down
```

---

### Serviço 2: Portainer

#### Estratégia: Deploy Paralelo e Teste

**Passo 1: Deploy do Portainer no Cluster**

```bash
# Deploy normal (não conflita pois usa rede overlay)
docker stack deploy -c /root/stack/stacks/portainer-stack.yml portainer

# Verificar
docker service ls | grep portainer
docker service logs portainer
```

**Passo 2: Acessar e Configurar**

```bash
# Acessar novo Portainer via Traefik
# https://portainer.seu-dominio.com

# Importar configurações do Portainer antigo (se necessário)
# O Portainer novo detectará automaticamente o swarm
```

**Passo 3: Validar Funcionamento**

- [ ] Consegue ver todos os nodes do cluster
- [ ] Consegue gerenciar stacks
- [ ] Consegue ver logs dos serviços
- [ ] Todas as funcionalidades estão operacionais

**Passo 4: Desligar Portainer Antigo**

```bash
# Após 24h de validação
# No manager01
docker stop <container-portainer-antigo>
docker rm <container-portainer-antigo>
```

---

### Serviço 3: n8n

#### Estratégia: Migração de Dados + Deploy Paralelo

**Passo 1: Preparar Banco de Dados**

```bash
# Se n8n usa banco de dados, preparar no db01
ssh root@<IP_DB01>
docker exec -it postgres psql -U postgres -c "CREATE DATABASE n8n;"
docker exec -it postgres psql -U postgres -c "CREATE USER n8n WITH PASSWORD 'senha-segura';"
docker exec -it postgres psql -U postgres -c "GRANT ALL PRIVILEGES ON DATABASE n8n TO n8n;"
```

**Passo 2: Fazer Backup dos Dados do n8n**

```bash
# No manager01
# Se n8n usa volume
docker run --rm \
    -v n8n-data:/data:ro \
    -v $(pwd):/backup \
    alpine tar czf /backup/n8n-backup.tar.gz -C /data .

# Se n8n usa banco de dados, fazer dump
# [comandos específicos dependendo do banco usado]
```

**Passo 3: Deploy do n8n no Cluster**

```bash
# Editar n8n-stack.yml com configurações corretas
# Substituir variáveis de ambiente

docker stack deploy -c /root/stack/stacks/n8n-stack.yml n8n

# Verificar
docker service ls | grep n8n
docker service logs n8n
```

**Passo 4: Restaurar Dados**

```bash
# Se usar volume
docker run --rm \
    -v n8n-data:/data \
    -v $(pwd):/backup \
    alpine sh -c "cd /data && tar xzf /backup/n8n-backup.tar.gz"

# Se usar banco de dados, restaurar dump
# [comandos específicos]
```

**Passo 5: Testar n8n Novo**

- [ ] Acessar via Traefik: https://n8n.seu-dominio.com
- [ ] Verificar workflows existentes
- [ ] Testar execução de um workflow simples
- [ ] Verificar conexões e credenciais

**Passo 6: Migrar Tráfego**

```bash
# Atualizar DNS ou configuração do Traefik
# n8n.seu-dominio.com -> novo serviço

# Monitorar por 24-48h
```

**Passo 7: Desligar n8n Antigo**

```bash
# Após validação completa
# No manager01
docker stop <container-n8n-antigo>
docker rm <container-n8n-antigo>
```

---

### Serviço 4: Observabilidade

#### Estratégia: Deploy Paralelo (Não Afeta Produção)

**Passo 1: Deploy da Stack de Observabilidade**

```bash
# Observabilidade não afeta produção, pode fazer deploy direto
cd /root/stack/stacks
docker stack deploy -c observability-stack.yml observability

# Verificar
docker service ls | grep -E "(prometheus|grafana|loki|promtail)"
```

**Passo 2: Configurar Dashboards**

- [ ] Acessar Grafana: https://grafana.seu-dominio.com
- [ ] Importar dashboards existentes (se houver)
- [ ] Configurar datasources (Prometheus, Loki)
- [ ] Criar alertas

**Passo 3: Validar Coleta de Métricas**

- [ ] Prometheus coletando métricas dos nodes
- [ ] Grafana exibindo dashboards corretamente
- [ ] Loki coletando logs
- [ ] Promtail funcionando em todos os nodes

**Passo 4: Desligar Observabilidade Antiga**

```bash
# Após validação (observabilidade não é crítica)
# No manager01
docker stop <containers-observabilidade-antiga>
docker rm <containers-observabilidade-antiga>
```

---

## ✅ Checklist Final de Validação

Antes de desligar qualquer serviço antigo, validar:

- [ ] Todos os serviços novos estão rodando e saudáveis
- [ ] Logs não mostram erros críticos
- [ ] Métricas de performance estão normais
- [ ] Testes funcionais passaram
- [ ] Usuários não reportaram problemas
- [ ] Backup completo foi feito
- [ ] Plano de rollback está pronto

## 🔙 Plano de Rollback

Se algo der errado, você pode reverter rapidamente:

### Rollback Rápido

```bash
# 1. Parar serviços novos
docker stack rm traefik portainer n8n observability

# 2. Reativar serviços antigos no manager01
# [comandos específicos dependendo de como estavam rodando]

# 3. Reverter DNS (se mudou)
# [reverter para IP antigo]

# 4. Restaurar volumes (se necessário)
docker run --rm \
    -v volume-antigo:/data \
    -v $(pwd)/backups:/backup \
    alpine sh -c "cd /data && tar xzf /backup/volume-backup.tar.gz"
```

## 📊 Cronograma Sugerido

### Semana 1: Preparação
- Dia 1-2: Backup e inventário
- Dia 3-4: Deploy de infraestrutura (rede, labels)
- Dia 5-7: Deploy e teste de Traefik

### Semana 2: Migração Crítica
- Dia 1-3: Migração completa do Traefik
- Dia 4-5: Migração do Portainer
- Dia 6-7: Validação e monitoramento

### Semana 3: Migração de Aplicações
- Dia 1-3: Migração do n8n
- Dia 4-5: Deploy de Observabilidade
- Dia 6-7: Validação completa

### Semana 4: Finalização
- Dia 1-3: Monitoramento intensivo
- Dia 4-5: Desligar serviços antigos
- Dia 6-7: Limpeza e documentação

## 🆘 Troubleshooting

### Serviço não inicia no novo cluster
```bash
# Ver logs detalhados
docker service ps <service-name> --no-trunc
docker service logs <service-name>

# Verificar constraints
docker service inspect <service-name> --pretty

# Verificar recursos disponíveis
docker node ps
```

### Problemas de conectividade
```bash
# Verificar rede overlay
docker network inspect cluster-network

# Testar conectividade entre containers
docker exec -it <container> ping <outro-container>
```

### Problemas de performance
```bash
# Monitorar recursos
docker stats

# Verificar se há nodes sobrecarregados
docker node ps
```

## 📝 Notas Importantes

1. **Nunca desligue serviços antigos antes de validar os novos por pelo menos 24-48 horas**
2. **Mantenha backups atualizados durante toda a migração**
3. **Comunique usuários sobre possíveis mudanças de DNS**
4. **Monitore métricas de performance durante a migração**
5. **Tenha um plano de rollback sempre pronto**

## 🎯 Resumo da Estratégia

```
┌─────────────────────────────────────────────────────────┐
│              MIGRAÇÃO ZERO-DOWNTIME                      │
├─────────────────────────────────────────────────────────┤
│                                                           │
│  1. Deploy Paralelo                                      │
│     └─> Serviços novos rodam junto com antigos          │
│                                                           │
│  2. Teste Individual                                     │
│     └─> Cada serviço testado isoladamente               │
│                                                           │
│  3. Migração Gradual de Tráfego                         │
│     └─> DNS ou Load Balancer                            │
│                                                           │
│  4. Validação Extensiva                                 │
│     └─> 24-48h de monitoramento                         │
│                                                           │
│  5. Desligar Antigos                                    │
│     └─> Apenas após confirmação total                   │
│                                                           │
└─────────────────────────────────────────────────────────┘
```
