"""Exercise the Codespaces HTTP launcher and the real Workbench window in CI."""
import json
import subprocess
import time
from urllib.request import Request, urlopen

base = 'http://127.0.0.1:8310'
def get(path):
    with urlopen(base + path, timeout=10) as response:
        return json.load(response)

state = get('/api/status')
assert len(state['jobs']) == 10
req = Request(base+'/api/start', data=b'{"project":"html-workbench"}', headers={
    'Origin':base, 'Content-Type':'application/json', 'X-Lab-CSRF':state['csrf']})
with urlopen(req,timeout=10) as response:
    assert response.status == 202

for _ in range(100):
    job = get('/api/status')['jobs']['html-workbench']
    if job['state'] == 'ready':
        break
    if job['state'] == 'failed':
        raise RuntimeError(job['log'])
    time.sleep(2)
else:
    raise TimeoutError('Workbench did not open before the deadline')
tree = subprocess.check_output(['xwininfo','-root','-tree'],text=True)
assert 'Google Chrome' in tree or 'google-chrome' in tree
print('The private hub launched HTML Workbench and opened its original editor in the remote desktop.')
