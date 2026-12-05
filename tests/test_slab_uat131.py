"""Test distributed UAT inputs and local launcher. Not native UI acceptance."""
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch
import pytest
from qa import uat131_launcher as launch
from qa.evidence.slab_uat131.replay import replay,FIX

EXPECTED=json.loads((FIX.parent/'EXPECTED_RESULTS.json').read_text(encoding='utf-8'))

@pytest.fixture(scope='module')
def actual():return replay()

def test_fixture_hashes():
    assert set(EXPECTED['fixture_sha256'])=={x.name for x in FIX.iterdir() if x.is_file()}
    for name,h in EXPECTED['fixture_sha256'].items():assert sha256((FIX/name).read_bytes()).hexdigest()==h

def test_actual_distributed_input_replay(actual):
    for key in ('release','project_name','source','settings','catalogue','negative_control','guards','native_ui','engineering_acceptance'):
        assert actual[key]==EXPECTED[key],key
    for k in ('uls_dc','sls_dc'):assert actual['baseline'][k]==pytest.approx(EXPECTED['baseline'][k],rel=1e-9,abs=1e-9)
    assert actual['baseline']['status']=='Preview FAIL'
    assert not actual['engineering_acceptance']

@pytest.mark.parametrize('mode', [[],['--check-only']])
def test_launcher_blocks_missing_dependencies(mode):
    with patch.object(launch,'dependencies',return_value=({},['missing'])),patch.object(launch.subprocess,'run',side_effect=AssertionError('must not run')):
        assert launch.main(mode)==2

def test_launcher_check_only_does_not_start():
    with patch.object(launch,'dependencies',return_value=({},[])),patch.object(launch.subprocess,'run',side_effect=AssertionError('must not run')):
        assert launch.main(['--check-only'])==0

def test_launcher_local_only_and_preserves_child_exit():
    from types import SimpleNamespace
    with patch.object(launch,'dependencies',return_value=({},[])),patch.object(launch.subprocess,'run',return_value=SimpleNamespace(returncode=7)) as run:
        assert launch.main([])==7
    args,kw=run.call_args
    assert args[0]==launch.command() and kw['cwd']==launch.ROOT and not kw['check']
    assert '--server.address=127.0.0.1' in args[0] and '--server.port=8513' in args[0]
    assert '--browser.gatherUsageStats=false' in args[0]
    assert 'pip' not in args[0]
