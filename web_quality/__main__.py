import argparse
import json
from pathlib import Path
from . import audit_html

def main():
    p=argparse.ArgumentParser(description='Audit a local HTML file')
    p.add_argument('file',type=Path); p.add_argument('--allow-noindex',action='store_true'); p.add_argument('--min-images',type=int,default=0)
    a=p.parse_args()
    try:
        if a.file.stat().st_size>8_000_000: raise ValueError('File exceeds 8 MB')
        result=audit_html(a.file.read_text(encoding='utf-8'),not a.allow_noindex,a.min_images)
    except (OSError,ValueError) as e: p.error(str(e))
    print(json.dumps(result,ensure_ascii=False,indent=2)); return int(result['status']=='fail')
if __name__=='__main__': raise SystemExit(main())
