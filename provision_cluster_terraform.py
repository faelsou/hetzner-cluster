#!/usr/bin/env python3
"""
Script para provisionar o cluster após criação via Terraform
Lê os outputs do Terraform e configura o Docker Swarm
"""

import json
import subprocess
import sys
from pathlib import Path

def run_ssh_command(host, user, command, key_path=None, use_ipv6=False):
    """Executa comando SSH no servidor remoto"""
    ssh_cmd = ['ssh']
    if key_path:
        ssh_cmd.extend(['-i', key_path])
    if use_ipv6:
        ssh_cmd.append('-6')  # Forçar IPv6
    ssh_cmd.extend([
        '-o', 'StrictHostKeyChecking=no',
        '-o', 'UserKnownHostsFile=/dev/null',
        '-o', 'ConnectTimeout=10',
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

def wait_for_server(host, max_attempts=30):
    """Aguarda servidor estar acessível via SSH"""
    print(f"  ⏳ Aguardando servidor {host} estar pronto...")
    for i in range(max_attempts):
        success, _, _ = run_ssh_command(host, 'root', 'echo "OK"')
        if success:
            print(f"  ✅ Servidor {host} está pronto!")
            return True
        print(f"    Tentativa {i+1}/{max_attempts}...")
        import time
        time.sleep(10)
    return False

def init_swarm(host, user='root'):
    """Inicializa Docker Swarm no manager"""
    print(f"  🐝 Inicializando Docker Swarm em {host}...")
    
    # Verificar se já está inicializado
    success, stdout, _ = run_ssh_command(host, user, "docker info 2>/dev/null | grep -q 'Swarm: active' || echo 'not_active'")
    if 'not_active' not in stdout:
        print(f"  ✅ Swarm já está ativo em {host}")
        # Obter tokens
        success, worker_token, _ = run_ssh_command(host, user, "docker swarm join-token worker -q 2>/dev/null")
        success, manager_token, _ = run_ssh_command(host, user, "docker swarm join-token manager -q 2>/dev/null")
        return True, worker_token.strip(), manager_token.strip()
    
    # Obter IP privado ou público
    success, ip_output, _ = run_ssh_command(host, user, "hostname -I | awk '{print $1}'")
    advertise_addr = ip_output.strip()
    
    success, stdout, stderr = run_ssh_command(host, user, f"docker swarm init --advertise-addr {advertise_addr}")
    if not success:
        print(f"    ❌ Erro ao inicializar swarm: {stderr}")
        return False, None, None
    
    # Extrair tokens
    success, worker_token, _ = run_ssh_command(host, user, "docker swarm join-token worker -q")
    success, manager_token, _ = run_ssh_command(host, user, "docker swarm join-token manager -q")
    
    print(f"  ✅ Swarm inicializado em {host}")
    return True, worker_token.strip(), manager_token.strip()

def join_swarm(host, manager_ip, token, role='worker', user='root', use_ipv6=False):
    """Adiciona nó ao swarm"""
    print(f"  🔗 Conectando {host} ao swarm como {role}...")
    
    # Verificar se já está no swarm
    success, stdout, _ = run_ssh_command(host, user, "docker info 2>/dev/null | grep -q 'Swarm: active' || echo 'not_active'", use_ipv6=use_ipv6)
    if 'not_active' not in stdout:
        print(f"  ✅ {host} já está no swarm")
        return True
    
    command = f"docker swarm join --token {token} {manager_ip}:2377"
    success, stdout, stderr = run_ssh_command(host, user, command, use_ipv6=use_ipv6)
    
    if not success:
        print(f"    ❌ Erro ao conectar ao swarm: {stderr}")
        return False
    
    print(f"  ✅ {host} conectado ao swarm como {role}")
    return True

def check_postgres(host, user='root'):
    """Verifica se PostgreSQL está rodando"""
    print(f"  🗄️  Verificando PostgreSQL em {host}...")
    
    success, stdout, _ = run_ssh_command(host, user, "docker ps | grep -q postgres || echo 'not_running'")
    if 'not_running' in stdout:
        print(f"  ⚠️  PostgreSQL não está rodando, tentando iniciar...")
        success, _, stderr = run_ssh_command(host, user, "cd /opt/database && docker compose up -d")
        if success:
            print(f"  ✅ PostgreSQL iniciado")
        else:
            print(f"  ⚠️  Aviso: {stderr}")
    else:
        print(f"  ✅ PostgreSQL está rodando")
    
    return True

def main():
    print("="*60)
    print("🚀 PROVISIONAMENTO DO CLUSTER (Terraform)")
    print("="*60)
    
    # Carregar configuração
    config_path = Path('config.json')
    if not config_path.exists():
        print("❌ Arquivo config.json não encontrado!")
        sys.exit(1)
    
    with open(config_path, 'r') as f:
        config = json.load(f)
    
    manager01_ip = config.get('manager01_ip', '167.235.76.26')
    
    # Tentar ler outputs do Terraform
    terraform_output_path = Path('terraform/terraform.tfstate')
    servers = {}
    
    if terraform_output_path.exists():
        print("\n📋 Lendo outputs do Terraform...")
        try:
            import subprocess
            result = subprocess.run(
                ['terraform', 'output', '-json'],
                cwd='terraform',
                capture_output=True,
                text=True
            )
            if result.returncode == 0:
                outputs = json.loads(result.stdout)
                servers = {
                    'manager02': {'ip': outputs['manager02_ip']['value']},
                    'manager03': {'ip': outputs['manager03_ip']['value']},
                    'worker01': {'ip': outputs['worker01_ip']['value']},
                    'worker02': {'ip': outputs['worker02_ip']['value']},
                    'db01': {'ip': outputs['db01_ip']['value']}
                }
                print("✅ IPs obtidos do Terraform!")
        except Exception as e:
            print(f"⚠️  Não foi possível ler outputs do Terraform: {e}")
            print("   Você pode executar: terraform output -json > outputs.json")
    
    if not servers:
        # Tentar ler de arquivo outputs.json
        outputs_path = Path('terraform/outputs.json')
        if outputs_path.exists():
            with open(outputs_path, 'r') as f:
                outputs = json.load(f)
                servers = {
                    'manager02': {'ip': outputs['manager02_ip']['value']},
                    'manager03': {'ip': outputs['manager03_ip']['value']},
                    'worker01': {'ip': outputs['worker01_ip']['value']},
                    'worker02': {'ip': outputs['worker02_ip']['value']},
                    'db01': {'ip': outputs['db01_ip']['value']}
                }
        else:
            print("❌ Não foi possível obter IPs dos servidores!")
            print("   Execute: cd terraform && terraform output -json > ../terraform/outputs.json")
            sys.exit(1)
    
    print(f"\n📊 Servidores encontrados:")
    for name, info in servers.items():
        print(f"   {name}: {info['ip']}")
    
    # Aguardar servidores estarem prontos
    print("\n" + "="*60)
    print("1️⃣  AGUARDANDO SERVIDORES ESTAREM PRONTOS")
    print("="*60)
    
    all_servers = list(servers.values())
    for server in all_servers:
        wait_for_server(server['ip'])
    
    # Inicializar Swarm no manager01
    print("\n" + "="*60)
    print("2️⃣  INICIALIZANDO DOCKER SWARM")
    print("="*60)
    
    success, worker_token, manager_token = init_swarm(manager01_ip)
    if not success:
        print("❌ Falha ao inicializar swarm no manager01")
        sys.exit(1)
    
    # Conectar managers
    print("\n" + "="*60)
    print("3️⃣  CONECTANDO OUTROS MANAGERS")
    print("="*60)
    
    for manager_name in ['manager02', 'manager03']:
        join_swarm(servers[manager_name]['ip'], manager01_ip, manager_token, 'manager')
    
    # Conectar workers
    print("\n" + "="*60)
    print("4️⃣  CONECTANDO WORKERS")
    print("="*60)
    
    # Worker01 usa IPv4
    join_swarm(servers['worker01']['ip'], manager01_ip, worker_token, 'worker')
    
    # Worker02 pode usar IPv6 (verificar se é IPv6)
    worker02_ip = servers['worker02']['ip']
    use_ipv6 = ':' in worker02_ip  # IPv6 contém ':'
    if use_ipv6:
        print(f"  ℹ️  Worker02 usa IPv6: {worker02_ip}")
        print(f"  ⚠️  Certifique-se de ter conectividade IPv6")
    join_swarm(worker02_ip, manager01_ip, worker_token, 'worker', use_ipv6=use_ipv6)
    
    # Verificar PostgreSQL (se db01 foi criado)
    # Nota: Se o limite de servidores foi atingido, PostgreSQL deve ser instalado no manager01
    if 'db01' in servers:
        print("\n" + "="*60)
        print("5️⃣  VERIFICANDO POSTGRESQL")
        print("="*60)
        check_postgres(servers['db01']['ip'])
    else:
        print("\n" + "="*60)
        print("5️⃣  POSTGRESQL")
        print("="*60)
        print("  ℹ️  db01 não foi criado (limite de servidores)")
        print("  📝 Instale PostgreSQL no manager01:")
        print("     ./install_postgres_manager01.sh")
        print("     ou")
        print(f"     ssh root@{manager01_ip} 'cd /opt/database && docker compose up -d'")
    
    # Verificar status do cluster
    print("\n" + "="*60)
    print("6️⃣  VERIFICANDO STATUS DO CLUSTER")
    print("="*60)
    
    success, output, _ = run_ssh_command(manager01_ip, 'root', "docker node ls")
    if success:
        print("\n📋 Nós do cluster:")
        print(output)
    
    print("\n" + "="*60)
    print("✅ PROVISIONAMENTO CONCLUÍDO!")
    print("="*60)
    print("\n📝 Informações do cluster:")
    print(f"   Manager principal: {manager01_ip}")
    print(f"   Managers: {servers['manager02']['ip']}, {servers['manager03']['ip']}")
    print(f"   Workers: {servers['worker01']['ip']}, {servers['worker02']['ip']}")
    print(f"   Database: {servers['db01']['ip']}")
    print("\n🔑 Conecte-se ao manager principal:")
    print(f"   ssh root@{manager01_ip}")

if __name__ == "__main__":
    main()
