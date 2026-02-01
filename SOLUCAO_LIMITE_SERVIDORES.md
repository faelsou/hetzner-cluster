# 🔧 Solução para Limite de Servidores Atingido

## Problema
A conta Hetzner atingiu o limite máximo de servidores permitidos. Isso impede a criação de novos servidores.

## ✅ Soluções Possíveis

### Opção 1: Verificar e Remover Servidores Não Utilizados (Recomendado)

1. **Acesse a console Hetzner:**
   https://console.hetzner.cloud/

2. **Vá em Servers** e liste todos os servidores

3. **Identifique servidores antigos ou não utilizados:**
   - Servidores de teste
   - Servidores antigos que não são mais necessários
   - Servidores parados/inativos

4. **Remova os servidores não utilizados:**
   - Clique no servidor
   - Vá em "Actions" → "Delete"
   - Confirme a exclusão

5. **Após remover, execute novamente:**
   ```bash
   cd terraform
   terraform apply
   ```

### Opção 2: Verificar Limite da Conta

O limite padrão da Hetzner Cloud é geralmente:
- **Conta gratuita/teste**: 1-3 servidores
- **Conta paga**: 10-20 servidores (pode variar)

**Para verificar seu limite:**
1. Acesse: https://console.hetzner.cloud/
2. Vá em **Settings** → **Limits**
3. Verifique o limite de servidores

### Opção 3: Solicitar Aumento de Limite

Se você precisa de mais servidores:

1. **Acesse o suporte:**
   https://console.hetzner.cloud/support

2. **Crie um ticket solicitando aumento:**
   - Explique que precisa para um cluster Docker Swarm
   - Informe quantos servidores precisa
   - Mencione que é para uso em produção

3. **Aguarde aprovação** (geralmente 24-48 horas)

### Opção 4: Usar Servidores Existentes

Se você já tem servidores suficientes, você pode:

1. **Reutilizar servidores existentes:**
   - Verifique se algum servidor existente pode ser usado como worker ou database
   - Atualize a configuração do Terraform para usar servidores existentes

2. **Importar servidores existentes para o Terraform:**
   ```bash
   terraform import hcloud_server.existing_server <SERVER_ID>
   ```

### Opção 5: Consolidar Serviços

Considere consolidar serviços em menos servidores:

- **Opção A**: Usar apenas 1 worker ao invés de 2
- **Opção B**: Executar PostgreSQL no manager01 ao invés de servidor dedicado
- **Opção C**: Usar um servidor maior que suporte múltiplas cargas de trabalho

## 🚀 Solução Rápida

### Passo 1: Listar Servidores Existentes

```bash
# Se tiver hcloud CLI instalado
hcloud server list

# Ou via console web
# https://console.hetzner.cloud/projects/[SEU_PROJECT]/servers
```

### Passo 2: Identificar Servidores para Remover

Procure por:
- Servidores com nomes como "test", "old", "backup"
- Servidores criados há muito tempo e não utilizados
- Servidores parados (stopped)

### Passo 3: Remover Servidores

Na console Hetzner:
1. Selecione o servidor
2. Clique em "Actions" → "Delete"
3. Confirme

### Passo 4: Recriar com Terraform

```bash
cd terraform
terraform apply
```

## 📊 Status Atual

### Servidores Criados pelo Terraform:
- ✅ manager02
- ✅ manager03  
- ✅ worker01
- ⚠️ worker02 (pendente - limite de IPs)
- ⚠️ db01 (pendente - limite de servidores)

### Servidores Existentes:
- ✅ manager01 (CPX32) - já existia antes

**Total**: 4 servidores criados + 1 existente = 5 servidores

## 💡 Recomendações

1. **Para desenvolvimento/teste:**
   - Use menos servidores (1 manager + 1 worker + 1 DB = 3 servidores)
   - Consolide serviços quando possível

2. **Para produção:**
   - Solicite aumento de limite ao suporte Hetzner
   - Justifique a necessidade (alta disponibilidade, cluster Docker Swarm)

3. **Alternativa temporária:**
   - Execute PostgreSQL no manager01
   - Use apenas 1 worker
   - Adicione mais servidores depois quando o limite for aumentado

## 📝 Nota Importante

O limite de servidores é por projeto na Hetzner Cloud. Se você tiver múltiplos projetos, pode criar servidores em projetos diferentes, mas isso não é recomendado para um cluster Docker Swarm que precisa de baixa latência entre nós.
