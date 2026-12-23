"""Check Syncthing's persistent NFS storage and single-writer deployment."""
from pathlib import Path
import yaml

root = Path(__file__).resolve().parents[1]
plays = yaml.safe_load((root / 'playbooks/swarm.yml').read_text())
standalone = yaml.safe_load((root / 'playbooks/syncthing.yml').read_text())[0]
assert standalone['hosts'] == 'container[0]' and standalone['roles'] == ['syncthing']
tasks = yaml.safe_load((root / 'roles/syncthing/tasks/main.yml').read_text())
nfs = yaml.safe_load((root / 'playbooks/nfs.yml').read_text())[0]
storage = yaml.safe_load((root / 'playbooks/storage.yml').read_text())[0]
pool = next(task['ansible.posix.mount'] for task in storage['tasks']
            if task.get('ansible.posix.mount', {}).get('path') == '/mnt/data')
assert {'noforget', 'inodecalc=path-hash'} <= set(pool['opts'].split(','))
assert any(task.get('ansible.builtin.include_role', {}).get('name') == 'syncthing'
           for task in plays[1]['tasks'])
config = next(task['ansible.builtin.file'] for task in nfs['tasks']
              if task['name'] == 'Crear el directorio de configuración de Syncthing')
assert config == {'path': '/mnt/data/Backup/.syncthing', 'state': 'directory',
                  'owner': '1000', 'group': '1000', 'mode': '0700'}
service = tasks[-1]['community.docker.docker_swarm_service']
assert service['user'] == '1000:1000' and service['replicas'] == 1
assert service['networks'] == []  # No connection to cloudflared's public-ingress.
assert service['update_config']['order'] == 'stop-first'
assert service['env']['STHOMEDIR'] == '/var/syncthing/.syncthing'
mount = service['mounts'][0]
assert mount['source'] == 'syncthing-backup-nfs41'
assert mount['target'] == '/var/syncthing' and mount['no_copy'] is True
assert mount['driver_config']['options']['device'] == ':/mnt/data/Backup'
assert 'nfsvers=4.1' in mount['driver_config']['options']['o'].split(',')
assert {(p['target_port'], p.get('protocol', 'tcp')) for p in service['publish']} == {
    (8384, 'tcp'), (22000, 'tcp'), (22000, 'udp'), (21027, 'udp')}
print('OK: Syncthing uses one replica and a new persistent NFS 4.1 volume')
