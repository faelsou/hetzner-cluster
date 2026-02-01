#!/usr/bin/env python3
"""
Script para provisionar o cluster após a criação dos servidores
Configura Docker Swarm, conecta workers, e prepara o servidor de banco de dados
"""

import json
import subprocess
import time
from pathlib import Path

def load_servers():
    """Carrega informações dos servidores criados"""
    with open('servers_created.json', 'r') as f:
        return json.load(f)

def load_config():
    """Carrega configuração"""
    with open('config.json', 'r') as f:
        return json.load(f)

def run_ssh_command(host, user, command, key_path=None):
    """Executa comando SSH no servidor remoto"""
    ssh_cmd = ['ssh']
    if key_path:
        ssh_cmd.extend(['-i', key_path])
    ssh_cmd.extend([
        '-o', 'StrictHostKeyChecking=no',
        '-o', 'UserKnownHostsFile=/dev/null',
        f'{user}@{host}',
        command
    ])
    
    try:
        result = subprocess.run(
            ssh_cmd,
            capture_output=True,
            text=True,
            timeout=300
        )
        return result.returncode == 0, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return False, "", "Timeout ao executar comando"
    except Exception as e:
        return False, "", str(e)

def install_docker(host, user='root'):
    """Instala Docker no servidor"""
    print(f"  📦 Instalando Docker em {host}...")
    
    commands = [
        "apt-get update",
        "apt-get install -y apt-transport-https ca-certificates curl gnupg lsb-release",
        "curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /usr/share/keyrings/docker-archive-keyring.gpg",
        'echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/docker-archive-keyring.gpg] https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" | tee /etc/apt/sources.list.d/docker.list > /dev/null',
        "apt-get update",
        "apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin",
        "systemctl enable docker",
        "systemctl start docker"
    ]
    
    for cmd in commands:
        success, stdout, stderr = run_ssh_command(host, user, cmd)
        if not success:
            print(f"    ❌ Erro ao executar: {cmd}")
            print(f"    {stderr}")
            return False
    
    print(f"  ✅ Docker instalado em {host}")
    return True

def init_swarm(host, user='root'):
    """Inicializa Docker Swarm no manager"""
    print(f"  🐝 Inicializando Docker Swarm em {host}...")
    
    # Verificar se já está inicializado
    success, stdout, _ = run_ssh_command(host, user, "docker info | grep -q 'Swarm: active'")
    if success:
        print(f"  ✅ Swarm já está ativo em {host}")
        return True
    
    success, stdout, stderr = run_ssh_command(host, user, "docker swarm init --advertise-addr $(hostname -I | awk '{print $1}')")
    if not success:
        print(f"    ❌ Erro ao inicializar swarm: {stderr}")
        return False
    
    # Extrair token de worker
    success, token_output, _ = run_ssh_command(host, user, "docker swarm join-token worker -q")
    worker_token = token_output.strip()
    
    # Extrair token de manager
    success, token_output, _ = run_ssh_command(host, user, "docker swarm join-token manager -q")
    manager_token = token_output.strip()
    
    print(f"  ✅ Swarm inicializado em {host}")
    return True, worker_token, manager_token

def join_swarm(host, manager_ip, token, role='worker', user='root'):
    """Adiciona nó ao swarm"""
    print(f"  🔗 Conectando {host} ao swarm como {role}...")
    
    # Verificar se já está no swarm
    success, stdout, _ = run_ssh_command(host, user, "docker info | grep -q 'Swarm: active'")
    if success:
        print(f"  ✅ {host} já está no swarm")
        return True
    
    command = f"docker swarm join --token {token} {manager_ip}:2377"
    success, stdout, stderr = run_ssh_command(host, user, command)
    
    if not success:
        print(f"    ❌ Erro ao conectar ao swarm: {stderr}")
        return False
    
    print(f"  ✅ {host} conectado ao swarm como {role}")
    return True

def setup_database(host, db_type='postgresql', user='root'):
    """Configura servidor de banco de dados com PostgreSQL"""
    print(f"  🗄️  Configurando servidor de banco de dados em {host}...")
    
    # Instalar Docker se necessário
    install_docker(host, user)
    
    # Criar diretório para dados
    commands = [
        "mkdir -p /opt/database/data",
        "chmod 755 /opt/database",
        "chown -R 999:999 /opt/database/data"
    ]
    
    for cmd in commands:
        success, _, stderr = run_ssh_command(host, user, cmd)
        if not success:
            print(f"    ⚠️  Aviso: {stderr}")
    
    if db_type.lower() == 'postgresql':
        print(f"  🐘 Instalando PostgreSQL...")
        
        # Parar container existente se houver
        run_ssh_command(host, user, "docker stop postgres 2>/dev/null || true")
        run_ssh_command(host, user, "docker rm postgres 2>/dev/null || true")
        
        # Criar arquivo .env para senha (você pode personalizar)
        env_content = """POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres_segura_123
POSTGRES_DB=appdb
POSTGRES_INITDB_ARGS=--encoding=UTF8 --locale=pt_BR.UTF-8
"""
        # Salvar senha temporariamente (em produção, use secrets)
        success, _, _ = run_ssh_command(host, user, f'echo "{env_content}" > /opt/database/.env')
        
        # Criar docker-compose.yml para PostgreSQL
        compose_content = """version: '3.8'
services:
  postgres:
    image: postgres:15-alpine
    container_name: postgres
    restart: unless-stopped
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: postgres_segura_123
      POSTGRES_DB: appdb
      POSTGRES_INITDB_ARGS: "--encoding=UTF8 --locale=pt_BR.UTF-8"
    volumes:
      - /opt/database/data:/var/lib/postgresql/data
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 10s
      timeout: 5s
      retries: 5
"""
        success, _, _ = run_ssh_command(host, user, f'cat > /opt/database/docker-compose.yml <<\'EOF\'\n{compose_content}\nEOF')
        
        # Iniciar PostgreSQL
        success, stdout, stderr = run_ssh_command(host, user, "cd /opt/database && docker compose up -d")
        if success:
            print(f"  ✅ PostgreSQL instalado e rodando em {host}")
            print(f"  📝 Credenciais padrão:")
            print(f"     Usuário: postgres")
            print(f"     Senha: postgres_segura_123")
            print(f"     Database: appdb")
            print(f"     Porta: 5432")
            print(f"  ⚠️  IMPORTANTE: Altere a senha padrão em produção!")
        else:
            print(f"    ❌ Erro ao iniciar PostgreSQL: {stderr}")
            return False
    
    print(f"  ✅ Servidor de banco de dados configurado em {host}")
    return True

def main():
    print("="*60)
    print("🚀 PROVISIONAMENTO DO CLUSTER")
    print("="*60)
    
    servers = load_servers()
    config = load_config()
    
    managers = [s for s in servers if 'manager' in s['name']]
    workers = [s for s in servers if 'worker' in s['name']]
    databases = [s for s in servers if 'db' in s['name']]
    
    # Ordenar managers (manager01 primeiro)
    managers.sort(key=lambda x: x['name'])
    
    print(f"\n📊 Servidores encontrados:")
    print(f"   Managers: {len(managers)}")
    print(f"   Workers: {len(workers)}")
    print(f"   Databases: {len(databases)}")
    
    # 1. Instalar Docker em todos os servidores
    print("\n" + "="*60)
    print("1️⃣  INSTALANDO DOCKER")
    print("="*60)
    
    all_servers = managers + workers + databases
    for server in all_servers:
        install_docker(server['ip'])
    
    # 2. Inicializar Swarm no primeiro manager
    print("\n" + "="*60)
    print("2️⃣  INICIALIZANDO DOCKER SWARM")
    print("="*60)
    
    manager01 = managers[0]
    result = init_swarm(manager01['ip'])
    
    if not result:
        print("❌ Falha ao inicializar swarm")
        return
    
    # Obter tokens do manager01
    success, worker_token, _ = run_ssh_command(manager01['ip'], 'root', "docker swarm join-token worker -q")
    worker_token = worker_token.strip()
    
    success, manager_token, _ = run_ssh_command(manager01['ip'], 'root', "docker swarm join-token manager -q")
    manager_token = manager_token.strip()
    
    # 3. Conectar outros managers
    print("\n" + "="*60)
    print("3️⃣  CONECTANDO OUTROS MANAGERS")
    print("="*60)
    
    for manager in managers[1:]:
        join_swarm(manager['ip'], manager01['ip'], manager_token, 'manager')
    
    # 4. Conectar workers
    print("\n" + "="*60)
    print("4️⃣  CONECTANDO WORKERS")
    print("="*60)
    
    for worker in workers:
        join_swarm(worker['ip'], manager01['ip'], worker_token, 'worker')
    
    # 5. Configurar banco de dados
    print("\n" + "="*60)
    print("5️⃣  CONFIGURANDO SERVIDOR DE BANCO DE DADOS")
    print("="*60)
    
    config = load_config()
    for db in databases:
        db_type = config['servers']['database'][0].get('database_type', 'postgresql')
        setup_database(db['ip'], db_type)
    
    # 6. Verificar status do cluster
    print("\n" + "="*60)
    print("6️⃣  VERIFICANDO STATUS DO CLUSTER")
    print("="*60)
    
    success, output, _ = run_ssh_command(manager01['ip'], 'root', "docker node ls")
    if success:
        print("\n📋 Nós do cluster:")
        print(output)
    
    print("\n" + "="*60)
    print("✅ PROVISIONAMENTO CONCLUÍDO!")
    print("="*60)
    print("\n📝 Próximos passos:")
    print("   1. Configure seu banco de dados no servidor db01")
    print("   2. Configure redes privadas se necessário")
    print("   3. Deploy suas aplicações no cluster")
    print(f"\n🔑 Manager principal: {manager01['ip']}")
    print(f"   Conecte-se: ssh root@{manager01['ip']}")

if __name__ == "__main__":
    main()
