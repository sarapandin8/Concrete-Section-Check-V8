import sys,types,os
sys.path[:0]=[os.getcwd(),os.path.join(os.getcwd(),'tests')]
import conftest
if 'streamlit.testing.v1' not in sys.modules:
    testing=types.ModuleType('streamlit.testing');testing.__path__=[]
    v1=types.ModuleType('streamlit.testing.v1')
    class Unavailable:
        @classmethod
        def from_file(cls,*a,**k):raise RuntimeError('Native Streamlit unavailable; UI test excluded.')
    v1.AppTest=Unavailable;sys.modules['streamlit.testing']=testing;sys.modules['streamlit.testing.v1']=v1
import pytest
raise SystemExit(pytest.main(['-q','-s','-p','no:cacheprovider','tests/test_slab_report123.py','tests/test_slab_integrated122.py','tests/test_slab_crack121.py','tests/test_slab_detail120.py','tests/test_slab_optimize119.py','tests/test_slab_advisor118.py','tests/test_slab_design66.py','tests/test_slab_visual117.py','tests/test_slab_smooth116.py','tests/test_slab_shell56.py','tests/test_slab_aashto63.py','--disable-warnings']))
