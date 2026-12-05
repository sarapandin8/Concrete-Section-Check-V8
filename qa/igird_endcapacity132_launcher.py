"""Local-only launcher for ENDCAPACITY132, on existing isolated runtime; no installs."""
from __future__ import annotations
import argparse,json,subprocess,sys
from pathlib import Path
from qa.native_release125 import dependencies
ROOT=Path(__file__).resolve().parents[1]
PORT=8514

def command():
    return [sys.executable,'-m','streamlit','run',str(ROOT/'app.py'),
            '--server.address=127.0.0.1',f'--server.port={PORT}',
            '--server.headless=true','--browser.gatherUsageStats=false']

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-only',action='store_true')
    args=parser.parse_args(argv)
    installed,issues=dependencies()
    print(json.dumps({'mode':'ENDCAPACITY132 local runtime dependency check; not native acceptance',
                      'installed':installed,'blockers':issues},indent=2),flush=True)
    if issues:
        print('BLOCKED: use an approved isolated Python 3.12 environment. No packages installed.',flush=True);return 2
    if args.check_only:return 0
    print(f'Open http://127.0.0.1:{PORT} in your browser. Ctrl+C stops the UAT server. Native acceptance remains separate.',flush=True)
    try:return subprocess.run(command(),cwd=ROOT,check=False).returncode
    except KeyboardInterrupt:return 130

if __name__=='__main__':raise SystemExit(main())
