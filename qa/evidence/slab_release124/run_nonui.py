import sys,types,os
sys.path[:0]=[os.getcwd(),os.path.join(os.getcwd(),'tests')]
import conftest
if getattr(sys.modules.get('streamlit'), '__file__', None) is None or type(sys.modules.get('streamlit')).__name__ == '_StreamlitStub':
    testing=types.ModuleType('streamlit.testing');testing.__path__=[]
    v1=types.ModuleType('streamlit.testing.v1')
    class Unavailable:
        @classmethod
        def from_file(cls,*a,**k):raise RuntimeError('Native Streamlit unavailable; UI test excluded.')
    v1.AppTest=Unavailable;sys.modules['streamlit.testing']=testing;sys.modules['streamlit.testing.v1']=v1
import pytest
raise SystemExit(pytest.main(sys.argv[1:]))
