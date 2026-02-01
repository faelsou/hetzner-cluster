# Cluster Hetzner - Guia de Criação e Provisionamento

Este guia ajuda você a criar e provisionar um cluster com 6 VPS na Hetzner Cloud usando **Terraform**.

## 🚀 Método Recomendado: Terraform

Este projeto usa Terraform para provisionar a infraestrutura de forma declarativa e idempotente.

## 📋 Estrutura do Cluster

- **3 Managers**: 
  - manager01 (existente - CPX32)
  - manager02 (CX23 - 2 vCPU, 4GB RAM, 40GB SSD)
  - manager03 (CX23 - 2 vCPU, 4GB RAM, 40GB SSD)
- **2 Workers**: 
  - worker01 (CX33 - 4 vCPU, 8GB RAM, 80GB SSD)
  - worker02 (CX33 - 4 vCPU, 8GB RAM, 80GB SSD)
- **1 Database**: 
  - db01 (CX33 - 4 vCPU, 8GB RAM, 80GB SSD) com PostgreSQL

## 🔧 Pré-requisitos

1. **Conta Hetzner Cloud** com créditos disponíveis
2. **Token de API** da Hetzner
3. **Terraform** instalado (versão >= 1.0)
4. **Python 3.8+** instalado (para script de provisionamento do cluster)
5. **Acesso SSH** aos servidores (chaves SSH configuradas - opcional)

## 📝 Passo 1: Obter Token da API Hetzner

1. Acesse: https://console.hetzner.cloud/
2. Vá em **Security** → **API Tokens**
3. Clique em **Generate API Token**
4. Copie o token gerado

## 📝 Passo 2: Configurar Terraform

1. **Copie o arquivo de exemplo**:
   ```bash
   cd terraform
   cp terraform.tfvars.example terraform.tfvars
   ```

2. **Edite `terraform.tfvars`** com suas configurações:
   ```hcl
   hetzner_token = "SEU_TOKEN_AQUI"
   location      = "nbg1"
   datacenter    = "nbg1-dc3"
   ssh_key_name  = ""  # Opcional: nome da sua chave SSH na Hetzner
   manager01_ip  = "167.235.76.26"
   postgres_password = "sua_senha_segura_aqui"
   ```

## 📝 Passo 3: Inicializar Terraform

```bash
cd terraform
terraform init
```

Isso irá baixar o provider da Hetzner Cloud.

## 📝 Passo 4: Revisar Plano de Execução

Antes de criar os recursos, revise o que será criado:

```bash
terraform plan
```

Você verá:
- 2 managers (CX23)
- 2 workers (CX33)
- 1 servidor de banco de dados (CX33)

## 📝 Passo 5: Criar os Servidores

Execute o Terraform para criar os servidores:

```bash
terraform apply
```

Digite `yes` quando solicitado. O Terraform irá:
- ✅ Criar 2 managers (manager02, manager03) - tipo CX23
- ✅ Criar 2 workers (worker01, worker02) - tipo CX33
- ✅ Criar 1 servidor de banco de dados (db01) - tipo CX33
- ✅ Instalar Docker automaticamente via cloud-init
- ✅ Configurar PostgreSQL no servidor de banco de dados

**Tempo estimado**: 3-5 minutos

## 📝 Passo 6: Provisionar o Cluster Docker Swarm

Após os servidores serem criados, execute o script de provisionamento:

```bash
cd ..
python3 provision_cluster_terraform.py
```

Este script irá:
- ✅ Ler os IPs dos servidores criados via Terraform
- ✅ Aguardar servidores estarem prontos
- ✅ Inicializar Docker Swarm no manager01 (se ainda não estiver)
- ✅ Conectar os outros managers ao swarm
- ✅ Conectar os workers ao swarm
- ✅ Verificar PostgreSQL

**Alternativa manual**: Você pode ver os comandos no output do Terraform:
```bash
cd terraform
terraform output provisioning_commands
```

## 📋 Verificar Outputs do Terraform

Para ver os IPs dos servidores criados:

```bash
cd terraform
terraform output
```

Ou para ver em formato JSON:
```bash
terraform output -json
```

## 🔍 Verificação Manual

### Verificar status do cluster:

```bash
ssh root@<IP_MANAGER01>
docker node ls
```

Você deve ver todos os 6 nós listados:
- 3 managers (incluindo manager01)
- 2 workers
- 1 database (não conectado ao swarm, apenas preparado)

### Verificar serviços:

```bash
docker service ls
docker node inspect <NODE_NAME> --pretty
```

## 🗄️ Configuração do Banco de Dados

O servidor `db01` será automaticamente configurado com **PostgreSQL 15** durante o provisionamento.

### Credenciais Padrão:
- **Usuário**: `postgres`
- **Senha**: `postgres_segura_123`
- **Database**: `appdb`
- **Porta**: `5432`

### ⚠️ IMPORTANTE - Segurança:
**Altere a senha padrão imediatamente após o provisionamento!**

```bash
ssh root@<IP_DB01>
cd /opt/database
# Edite o arquivo docker-compose.yml e altere POSTGRES_PASSWORD
nano docker-compose.yml
# Reinicie o container
docker compose down && docker compose up -d
```

### Conectar ao PostgreSQL:
```bash
# De qualquer servidor do cluster
psql -h <IP_DB01> -U postgres -d appdb
```

### Backup do Banco de Dados:
```bash
ssh root@<IP_DB01>
docker exec postgres pg_dump -U postgres appdb > backup_$(date +%Y%m%d).sql
```

## 📊 Custos Estimados

### Servidores a criar:
- **2x CX23** (managers): €2,99/mês cada = **€5,98/mês**
- **3x CX33** (2 workers + 1 DB): €4,99/mês cada = **€14,97/mês**

### Total:
- **5 novos servidores**: **€20,95/mês**
- **Manager01 existente** (CPX32): €10,49/mês
- **Total do cluster**: **~€31,44/mês**

### Detalhamento:
- manager01 (CPX32): €10,49/mês
- manager02 (CX23): €2,99/mês
- manager03 (CX23): €2,99/mês
- worker01 (CX33): €4,99/mês
- worker02 (CX33): €4,99/mês
- db01 (CX33): €4,99/mês

## 🔒 Segurança

1. **Configure firewall** na console Hetzner
2. **Use chaves SSH** ao invés de senhas
3. **Configure rede privada** para comunicação entre servidores
4. **Ative backups** se necessário (custo adicional)

## 🆘 Troubleshooting

### Erro ao criar servidor:
- Verifique se há créditos suficientes na conta
- Confirme que o token da API está correto
- Verifique se o tipo de servidor está disponível na localização

### Erro ao conectar ao swarm:
- Verifique conectividade de rede entre servidores
- Confirme que a porta 2377 está aberta no firewall
- Verifique logs: `journalctl -u docker`

### Servidor não responde SSH:
- Aguarde alguns minutos após a criação
- Verifique se o servidor está rodando na console Hetzner
- Tente acessar via console web da Hetzner

## 🚀 Distribuição de Serviços para Produção

Após criar o cluster, você precisará distribuir os serviços que atualmente rodam no `manager01` para o novo cluster.

**📖 Veja o guia completo**: [DISTRIBUICAO_PRODUCAO.md](./DISTRIBUICAO_PRODUCAO.md)

Este guia inclui:
- ✅ Estratégia de distribuição recomendada (Traefik, Portainer, n8n, Observabilidade)
- ✅ Configurações Docker Swarm prontas para uso
- ✅ Checklist completo de migração
- ✅ Scripts auxiliares para deploy

**Arquivos de configuração prontos**: Veja o diretório [`stacks/`](./stacks/) com todos os arquivos necessários.

## 📚 Recursos Adicionais

- [Documentação Hetzner Cloud API](https://docs.hetzner.cloud/)
- [Docker Swarm Documentation](https://docs.docker.com/engine/swarm/)
- [Python Hetzner Cloud SDK](https://github.com/hetznercloud/hcloud-python)

## 📝 Notas

- Os scripts assumem acesso root via SSH
- Todos os servidores usam Ubuntu 24.04
- O tipo de servidor pode ser alterado em `config.json`
- A localização padrão é `nbg1` (Nuremberg), mas pode ser alterada
# hetzner-cluster
