#!/usr/bin/env python3
"""
Script para criar servidores VPS na Hetzner Cloud
Requer: pip install hcloud
"""

import json
import time
from hcloud import Client
from hcloud.servers.domain import Server
from hcloud.images.domain import Image
from hcloud.server_types.domain import ServerType
from hcloud.locations.domain import Location

def load_config():
    """Carrega configuração do arquivo config.json"""
    with open('config.json', 'r') as f:
        return json.load(f)

def create_server(client, name, server_type, image_name, location_name, ssh_keys=None):
    """Cria um servidor na Hetzner Cloud"""
    print(f"\n🔄 Criando servidor: {name}...")
    
    # Obter localização
    location = client.locations.get_by_name(location_name)
    if not location:
        raise ValueError(f"Localização '{location_name}' não encontrada")
    
    # Obter tipo de servidor
    server_type_obj = client.server_types.get_by_name(server_type)
    if not server_type_obj:
        raise ValueError(f"Tipo de servidor '{server_type}' não encontrado")
    
    # Obter imagem
    images = client.images.get_all(type=Image.TYPE_SNAPSHOT)
    image = None
    for img in images:
        if image_name in img.name.lower():
            image = img
            break
    
    if not image:
        # Tentar obter imagem do sistema
        images = client.images.get_all(type=Image.TYPE_SYSTEM)
        for img in images:
            if image_name in img.name.lower():
                image = img
                break
    
    if not image:
        raise ValueError(f"Imagem '{image_name}' não encontrada")
    
    # Preparar parâmetros
    params = {
        "name": name,
        "server_type": server_type_obj,
        "image": image,
        "location": location,
        "ssh_keys": ssh_keys or []
    }
    
    # Criar servidor
    response = client.servers.create(**params)
    server = response.server
    
    print(f"✅ Servidor {name} criado! ID: {server.id}")
    print(f"   IP Público: {server.public_net.ipv4.ip}")
    print(f"   Status: {server.status}")
    
    # Aguardar servidor estar pronto
    print(f"   Aguardando servidor estar pronto...")
    while server.status != Server.STATUS_RUNNING:
        time.sleep(2)
        server = client.servers.get_by_id(server.id)
        print(f"   Status atual: {server.status}")
    
    print(f"✅ Servidor {name} está pronto!")
    return server

def main():
    config = load_config()
    
    # Verificar token
    api_token = config['hetzner']['api_token']
    if api_token == "SEU_TOKEN_AQUI":
        print("❌ ERRO: Configure seu token da API Hetzner no arquivo config.json")
        print("   Obtenha seu token em: https://console.hetzner.cloud/")
        return
    
    # Inicializar cliente
    client = Client(token=api_token)
    
    # Obter chaves SSH se configuradas
    ssh_keys = []
    if config['hetzner'].get('ssh_keys'):
        for key_name in config['hetzner']['ssh_keys']:
            key = client.ssh_keys.get_by_name(key_name)
            if key:
                ssh_keys.append(key)
                print(f"✅ Chave SSH encontrada: {key_name}")
    
    location = config['hetzner']['location']
    servers_created = []
    
    # Criar managers
    print("\n" + "="*60)
    print("📦 CRIANDO MANAGERS")
    print("="*60)
    for manager in config['servers']['managers']:
        if manager['status'] == 'to_create':
            server = create_server(
                client=client,
                name=manager['name'],
                server_type=manager['type'],
                image_name=manager['image'],
                location_name=location,
                ssh_keys=ssh_keys
            )
            servers_created.append({
                'name': manager['name'],
                'id': server.id,
                'ip': server.public_net.ipv4.ip,
                'type': manager['type']
            })
    
    # Criar workers
    print("\n" + "="*60)
    print("📦 CRIANDO WORKERS")
    print("="*60)
    for worker in config['servers']['workers']:
        if worker['status'] == 'to_create':
            server = create_server(
                client=client,
                name=worker['name'],
                server_type=worker['type'],
                image_name=worker['image'],
                location_name=location,
                ssh_keys=ssh_keys
            )
            servers_created.append({
                'name': worker['name'],
                'id': server.id,
                'ip': server.public_net.ipv4.ip,
                'type': worker['type']
            })
    
    # Criar database
    print("\n" + "="*60)
    print("📦 CRIANDO SERVIDOR DE BANCO DE DADOS")
    print("="*60)
    for db in config['servers']['database']:
        if db['status'] == 'to_create':
            server = create_server(
                client=client,
                name=db['name'],
                server_type=db['type'],
                image_name=db['image'],
                location_name=location,
                ssh_keys=ssh_keys
            )
            servers_created.append({
                'name': db['name'],
                'id': server.id,
                'ip': server.public_net.ipv4.ip,
                'type': db['type']
            })
    
    # Salvar informações dos servidores criados
    print("\n" + "="*60)
    print("📋 RESUMO DOS SERVIDORES CRIADOS")
    print("="*60)
    
    # Adicionar manager01 existente
    manager01 = config['servers']['managers'][0]
    servers_created.insert(0, {
        'name': manager01['name'],
        'ip': manager01['ip'],
        'type': manager01['type'],
        'status': 'existing'
    })
    
    with open('servers_created.json', 'w') as f:
        json.dump(servers_created, f, indent=2)
    
    print("\nServidores criados:")
    for server in servers_created:
        status = server.get('status', 'new')
        print(f"  ✅ {server['name']:15} | IP: {server['ip']:15} | Tipo: {server['type']:8} | Status: {status}")
    
    print(f"\n✅ Informações salvas em: servers_created.json")
    print("\n📝 Próximo passo: Execute o script de provisionamento:")
    print("   python3 provision_cluster.py")

if __name__ == "__main__":
    main()
