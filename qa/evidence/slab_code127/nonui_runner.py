import os,sys,types
sys.path[:0]=[os.getcwd(),os.path.join(os.getcwd(),'tests')]
import conftest
if isinstance(sys.modules['streamlit'],conftest._StreamlitStub):
    testing=types.ModuleType('streamlit.testing');v1=types.ModuleType('streamlit.testing.v1')
    class AppTest:
        @classmethod
        def from_file(cls,*a,**kw):raise RuntimeError('Native UI not available; do not run UI tests with shim')
    v1.AppTest=AppTest;testing.v1=v1;sys.modules[testing.__name__]=testing;sys.modules[v1.__name__]=v1
import pytest
raise SystemExit(pytest.main(sys.argv[1:]))
