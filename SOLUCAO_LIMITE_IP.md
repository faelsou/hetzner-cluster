# 🔧 Solução para Limite de IPs Primários Excedido

## Problema
A conta Hetzner atingiu o limite de IPs primários (Primary IPs). Isso impede a criação do `worker02`.

## ✅ Soluções Possíveis

### Opção 1: Remover IPs Primários Não Utilizados (Recomendado)

1. Acesse a console Hetzner: https://console.hetzner.cloud/
2. Vá em **Networking** → **Primary IPs**
3. Verifique se há IPs primários não associados a servidores
4. Remova os IPs não utilizados

### Opção 2: Criar worker02 sem IPv4 Público

Modifique o `main.tf` para criar o worker02 apenas com IPv6:

```hcl
resource "hcloud_server" "worker02" {
  # ... outras configurações ...
  
  public_net {
    ipv4_enabled = false  # Desabilitar IPv4
    ipv6_enabled = true   # Manter IPv6
  }
}
```

**Nota**: Isso pode complicar o acesso SSH se você não tiver IPv6 configurado.

### Opção 3: Usar Rede Privada (Melhor para Produção)

Configure uma rede privada e crie o worker02 apenas com acesso privado:

```hcl
# Adicionar no main.tf
resource "hcloud_network" "cluster_network" {
  name     = "cluster-network"
  ip_range = "10.0.0.0/16"
}

resource "hcloud_network_subnet" "cluster_subnet" {
  network_id   = hcloud_network.cluster_network.id
  type         = "cloud"
  network_zone = "eu-central"
  ip_range     = "10.0.0.0/24"
}

# Modificar worker02
resource "hcloud_server" "worker02" {
  # ... outras configurações ...
  
  public_net {
    ipv4_enabled = false
    ipv6_enabled = true
  }
  
  networks {
    network_id = hcloud_network.cluster_network.id
  }
}
```

### Opção 4: Remover Servidor Antigo

Se você tem servidores antigos que não são mais necessários:

1. Identifique servidores antigos na console Hetzner
2. Remova-os (isso liberará o IP)
3. Execute `terraform apply` novamente

### Opção 5: Contatar Suporte Hetzner

Se você precisa de mais IPs:
1. Acesse: https://console.hetzner.cloud/support
2. Solicite aumento do limite de Primary IPs
3. Explique que precisa para um cluster Docker Swarm

## 🚀 Solução Rápida (Recomendada)

Execute este comando para verificar servidores existentes:

```bash
# Via API Hetzner (se tiver hcloud CLI)
hcloud server list

# Ou via console web
# https://console.hetzner.cloud/projects/[SEU_PROJECT]/servers
```

Depois, remova servidores não utilizados e tente novamente:

```bash
cd terraform
terraform apply
```

## 📝 Nota Importante

Para um cluster Docker Swarm, os workers não precisam necessariamente de IPs públicos se:
- Estiverem na mesma rede privada
- O acesso SSH for feito através de um bastion/jump host
- Você usar apenas IPv6

Mas para facilitar o provisionamento inicial, é melhor ter IPs públicos.
