"""Where Orbitus is, and its automation client, which these tools drive it through.

ORBITUS_HOME names an Orbitus source tree; without it, `orbitus` beside this
repository is used. The client is tools/orbitus_mcp/orbitus_mcp.py there.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
HOME = os.path.abspath(os.environ.get('ORBITUS_HOME') or os.path.join(PROJECT, '..', 'orbitus'))

for folder in ('orbitus_mcp', 'experiment', 'workflow'):
    sys.path.insert(0, os.path.join(HOME, 'tools', folder))
try:
    import orbitus_mcp as client  # noqa: E402,F401
except ImportError:
    raise SystemExit('No Orbitus source tree at %s. Set ORBITUS_HOME to one.' % HOME)
