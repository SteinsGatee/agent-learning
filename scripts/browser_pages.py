"""Build browser entry points and the upstream README index from the pinned checkouts."""
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'

def build_readers(projects):
    index = {}
    for key, name, _, _, description, usage, state, result, repo in projects:
        folder = ROOT / 'projects' / {'loopforge': 'LoopForge', 'planweave': 'PlanWeave'}.get(key, key)
        commit = subprocess.check_output(['git','-C',str(folder),'rev-parse','HEAD'], text=True).strip()
        candidates = ['README.zh-CN.md','README.zh.md','readme/README.zh-CN.md','docs/i18n/README.zh.md','README.md']
        documents = []
        license_path = folder / 'LICENSE'
        for filename in candidates:
            file = folder / filename
            if not file.is_file():
                continue
            chinese = filename != 'README.md' or key in {'dsh-world','memorybread'}
            entry = {'path':filename,'lang':'中文' if chinese else 'English'}
            if any(doc['lang'] == entry['lang'] for doc in documents):
                continue
            if license_path.is_file():
                destination = DOCS / 'read' / key
                destination.mkdir(exist_ok=True)
                entry['copy'] = key + '/' + ('zh.md' if chinese else 'en.md')
                shutil.copyfile(file, DOCS / 'read' / entry['copy'])
                shutil.copyfile(license_path, destination / 'LICENSE.txt')
            documents.append(entry)
        index[key] = dict(name=name,repo=repo,commit=commit,documents=documents,description=description,usage=usage,state=state,result=result)
    (DOCS/'read/projects.json').write_text(json.dumps(index,ensure_ascii=False,indent=2)+'\n')
