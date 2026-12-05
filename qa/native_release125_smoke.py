"""Child process for native renderer/Arrow/Word smoke (no substitutions)."""
import sys
from pathlib import Path
from qa.native_report_gate import smoke
if __name__=='__main__':
    print(smoke(Path(sys.argv[1])))
