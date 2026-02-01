# 🚀 Guia Rápido - Terraform

## Configuração Inicial

```bash
# 1. Ir para o diretório terraform
cd terraform

# 2. Copiar arquivo de configuração
cp terraform.tfvars.example terraform.tfvars

# 3. Editar terraform.tfvars com seu token
nano terraform.tfvars
```

## Executar

```bash
# Inicializar Terraform
terraform init

# Ver o que será criado
terraform plan

# Criar os servidores
terraform apply

# Ver os IPs criados
terraform output
```

## Provisionar Cluster

Após criar os servidores:

```bash
cd ..
python3 provision_cluster_terraform.py
```

## Destruir

```bash
cd terraform
terraform destroy
```
