"""Small, read-only Cloud diagnostics and an early low-headroom export guard."""
import gc
import sys
from time import sleep
from pathlib import Path
import platform
from importlib.metadata import version, PackageNotFoundError

RELEASE = 'REPORT.MEMORY149'
# Reclaim idle Chromium well before the hard 96 MiB safety threshold.
RECYCLE_HEADROOM_MIB = 384.


class ReportResourceError(RuntimeError):
    pass


def memory_snapshot():
    result = {}
    try:
        for line in Path('/proc/self/status').read_text().splitlines():
            if line.startswith('VmRSS:'):
                result['app_rss_mib'] = round(int(line.split()[1])/1024, 1)
                break
    except (OSError,ValueError,IndexError):
        pass
    candidates = [('/sys/fs/cgroup/memory.current','/sys/fs/cgroup/memory.max'),
        ('/sys/fs/cgroup/memory/memory.usage_in_bytes',
         '/sys/fs/cgroup/memory/memory.limit_in_bytes')]
    for current, limit in candidates:
        try:
            used = int(Path(current).read_text().strip())
            maximum = int(Path(limit).read_text().strip())
            if 0 < maximum < 2**60 and used >= 0:
                result.update(container_used_mib=round(used/1024**2,1),
                    container_limit_mib=round(maximum/1024**2,1),
                    container_headroom_mib=round((maximum-used)/1024**2,1))
                break
        except (OSError,ValueError):
            continue
    return result


def reclaim_export_memory(*, release_worker=True):
    """Best-effort reclaim of owned, idle report resources; never drop results."""
    from .figure_export import release_idle_renderer
    released = release_idle_renderer() if release_worker else False
    gc.collect()
    if sys.platform.startswith('linux'):
        # glibc may retain freed arenas; trim if available. No-op on other
        # allocators/platforms. This is not a substitute for the hard guard.
        try:
            import ctypes
            trim = ctypes.CDLL(None).malloc_trim
            trim.argtypes = [ctypes.c_size_t]
            trim.restype = ctypes.c_int
            trim(0)
        except (OSError, AttributeError):
            pass
    return released


def check_export_headroom(minimum_mib=96.):
    """Retire idle Chromium under pressure, then apply the original hard guard.

    No estimate is made when Cloud does not expose its memory accounting.
    All complete figures remain mandatory; the guard never deletes result data.
    """
    snapshot = memory_snapshot()
    if snapshot.get('container_headroom_mib', float('inf')) < max(minimum_mib, RECYCLE_HEADROOM_MIB):
        released = reclaim_export_memory()
        snapshot = memory_snapshot()
        # Descendant teardown and cgroup accounting can lag the worker wait.
        if released:
            for _ in range(5):
                if snapshot.get('container_headroom_mib', float('inf')) >= minimum_mib:
                    break
                sleep(.05)
                snapshot = memory_snapshot()
        if snapshot.get('container_headroom_mib', float('inf')) < minimum_mib:
            raise ReportResourceError('Report export stopped because the app container has '
                f"only {snapshot['container_headroom_mib']:.1f} MiB of memory headroom "
                f"({snapshot['container_used_mib']:.1f}/{snapshot['container_limit_mib']:.1f} MiB used) "
                'after releasing idle report rendering resources. '
                'Save your project inputs before rebooting. If this repeats after a fresh '
                'Analysis, the project needs a host with more memory. See the Cloud export log.')
    return snapshot


def environment_snapshot():
    def installed(name):
        try:
            return version(name)
        except PackageNotFoundError:
            return 'NOT INSTALLED'
    return {'release':RELEASE,'python':platform.python_version(),
        **{name:installed(name) for name in ('streamlit','pandas','plotly','kaleido','python-docx','pyarrow')},
        **memory_snapshot()}
