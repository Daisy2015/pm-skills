"""Workspace fixtures avoid Windows sandbox ACL issues with mode-0700 tempdirs."""
from pathlib import Path
import shutil
import uuid
import os
import tempfile

class WorkspaceTemporaryDirectory:
    def __init__(self,suffix='',prefix='tmp',dir=None,**kwargs):
        self.parent = Path(dir) if dir else Path(os.environ.get('S4_TEST_ROOT') or (Path(tempfile.gettempdir())/'s4-prototype-tests'))
        self.parent.mkdir(parents=True,exist_ok=True)
        self.path = self.parent/(prefix+str(uuid.uuid4())+suffix)
        self.path.mkdir()
        self.name = str(self.path)

    def __enter__(self):
        return self.name

    def cleanup(self):
        resolved = self.path.resolve()
        if resolved.parent != self.parent.resolve():
            raise RuntimeError('Fixture path escaped intended parent')
        if resolved.exists():
            shutil.rmtree(resolved)

    def __exit__(self,*args):
        self.cleanup()
