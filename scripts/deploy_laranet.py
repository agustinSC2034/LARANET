"""Safe, no-delete deployment of the static LARANET public site over explicit FTPS."""
import ftplib
import io
import os
import posixpath
import ssl
import subprocess
import sys
import uuid
from pathlib import Path, PurePosixPath

DIRS = {'alcances', 'assets', 'atencion', 'ayuda', 'datos-personales', 'js'}
EXTENSIONS = {'.html', '.css', '.js', '.json', '.svg', '.ico', '.png', '.jpg', '.jpeg', '.webp', '.avif', '.gif', '.pdf', '.woff', '.woff2', '.ttf', '.otf', '.mp4', '.webm', '.txt'}
MARKER = 'laranet-deploy-version.txt'


def allowed(name):
    p = PurePosixPath(name)
    if p.is_absolute() or any(part in ('.', '..') or part.startswith('.') for part in p.parts):
        return False
    if '\\' in name or any(ord(c) < 32 for c in name):
        return False
    return name == 'index.html' or (len(p.parts) > 1 and p.parts[0] in DIRS and p.suffix.lower() in EXTENSIONS and not any(part.lower() in {'config', 'secrets', 'node_modules', 'server', 'tests'} for part in p.parts))


def files_from_git():
    raw = subprocess.check_output(['git', 'ls-files', '-z'])
    names = sorted(n.decode('utf-8') for n in raw.split(b'\0') if n and allowed(n.decode('utf-8')))
    if 'index.html' not in names or not all(required in names for required in ('ayuda/index.html', 'atencion/index.html')):
        raise RuntimeError('Expected site entry points missing')
    files = []
    for name in names:
        p = Path(name)
        if not p.is_file() or p.is_symlink() or any(parent.is_symlink() for parent in p.parents):
            raise RuntimeError('Unexpected tracked path type')
        files.append((name, p.read_bytes()))
    return files


class Remote:
    def __init__(self, ftp):
        self.ftp = ftp
        self.catalog = {}
        self.current = None

    def cwd(self, dirpath):
        if self.current != dirpath:
            self.ftp.cwd('/' + dirpath if dirpath else '/')
            self.current = dirpath

    def entries(self, dirpath):
        if dirpath not in self.catalog:
            self.cwd(dirpath)
            self.catalog[dirpath] = {posixpath.basename(path.rstrip('/')) for path in self.ftp.nlst() if path.rstrip('/') not in ('', '.', '..')}
        return self.catalog[dirpath]

    def directory(self, dirpath, create=False):
        if dirpath in self.catalog:
            self.cwd(dirpath)
            return True
        current = ''
        for part in PurePosixPath(dirpath).parts if dirpath else ():
            parent = self.entries(current)
            candidate = posixpath.join(current, part)
            if part not in parent:
                if not create:
                    return False
                self.ftp.mkd('/' + candidate)
                parent.add(part)
                self.catalog[candidate] = set()
            self.cwd(candidate)  # fails rather than treating a file as a dir
            current = candidate
        return True

    def read(self, path):
        directory, name = posixpath.split(path)
        if not self.directory(directory) or name not in self.entries(directory):
            return None
        self.cwd(directory)
        data = io.BytesIO()
        self.ftp.retrbinary('RETR ' + name, data.write)
        return data.getvalue()

    def write(self, path, content):
        directory, name = posixpath.split(path)
        self.directory(directory, create=True)
        self.cwd(directory)
        tmp = '.laranet-tmp-' + uuid.uuid4().hex
        try:
            self.ftp.storbinary('STOR ' + tmp, io.BytesIO(content))
            self.ftp.rename(tmp, name)  # never delete the current live file first
        except Exception:
            try:
                self.ftp.delete(tmp)
            except ftplib.all_errors:
                pass
            raise
        self.entries(directory).add(name)

    def delete_new(self, path):
        directory, name = posixpath.split(path)
        self.cwd(directory)
        self.ftp.delete(name)
        self.entries(directory).discard(name)


def deploy(remote, files, sha, publish):
    existing = remote.read('index.html')
    if existing is None or b'laranet' not in existing.lower():
        raise RuntimeError('Remote site identity check failed; no writes performed')
    previous = remote.read(MARKER)
    marker = (sha + '\n').encode('ascii')
    if publish and previous == marker:
        print('Commit already published; skipping.')
        return
    changes = []
    for path, data in files:
        old = remote.read(path)
        if old != data:
            changes.append((path, data, old))
    print(f'Checked {len(files)} allowed files; {len(changes)} differ. Mode: {"publish" if publish else "verify"}.')
    for path, data, old in changes:
        kind = 'new file' if old is None else ('line endings only' if old.replace(b'\r\n', b'\n') == data.replace(b'\r\n', b'\n') else 'content changed')
        print(f'  {path}: {kind}', flush=True)
    if not publish:
        return
    # Assets before HTML so new references are likelier to work during upload.
    changes.sort(key=lambda item: (item[0].endswith('.html'), item[0] == 'index.html', item[0]))
    completed = []
    try:
        for path, data, old in changes:
            remote.write(path, data)
            completed.append((path, old))
            if remote.read(path) != data:
                raise RuntimeError('Uploaded file did not match source bytes')
        remote.write(MARKER, marker)
        completed.append((MARKER, previous))
        if remote.read(MARKER) != marker:
            raise RuntimeError('Deployment marker verification failed')
    except Exception:
        failures = 0
        for path, old in reversed(completed):
            try:
                remote.delete_new(path) if old is None else remote.write(path, old)
            except Exception:
                failures += 1
        print(f'Publish failed; attempted rollback of {len(completed)} writes, {failures} rollback failures.')
        raise
    print(f'Published and verified {len(changes)} changed files; commit {sha}. No unrelated files removed.')


def main():
    mode = os.environ.get('DEPLOY_MODE', 'verify')
    if mode not in ('verify', 'publish'):
        raise ValueError('Invalid mode')
    sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    files = files_from_git()
    # Exact TLS certificate/hostname validation; never fall back to cleartext FTP.
    host = os.environ['LARANET_FTPS_HOST']
    with ftplib.FTP_TLS(context=ssl.create_default_context(), timeout=40) as ftp:
        ftp.connect(host, 21)
        ftp.login(os.environ['LARANET_FTPS_USER'], os.environ['LARANET_FTPS_PASSWORD'])
        ftp.prot_p()
        deploy(Remote(ftp), files, sha, publish=mode == 'publish')


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        # Avoid leaking FTP responses (which may include the account name or paths).
        print(f'Deployment failed ({type(error).__name__}); inspect configuration or retry after review.', file=sys.stderr)
        sys.exit(1)
