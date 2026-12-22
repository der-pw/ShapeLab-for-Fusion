"""Local preset persistence, independent of Fusion documents."""
import json
from pathlib import Path
from .geometry import Settings

PATH=Path.home()/'.shapelab'/'settings.json'

def load():
    try:
        data=json.loads(PATH.read_text(encoding='utf-8'))
        if isinstance(data,dict):
            update_check=data.get('update_check_v2',{})
            return {'last': data.get('last',{}), 'presets':data.get('presets',{}),
                    'update_check_v2':update_check if isinstance(update_check,dict) else {}}
    except (OSError,ValueError,TypeError):
        pass
    return {'last':{},'presets':{},'update_check_v2':{}}

def save(data):
    PATH.parent.mkdir(parents=True,exist_ok=True)
    tmp=PATH.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    tmp.replace(PATH)
