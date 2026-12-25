"""Validate the offline release and make exact print-shop and whole-project archives."""
import json
import re
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile, ZIP_DEFLATED

import trimesh

from parts import ROOT, KITS


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in ('href', 'src', 'poster'):
                self.urls.append(value)
            if key == 'id':
                if value in self.ids:
                    raise ValueError('Repeated ID: '+value)
                self.ids.add(value)


def check_links():
    pages = {}
    for f in ROOT.rglob('*.html'):
        links = Links()
        links.feed(f.read_text(encoding='utf-8'))
        pages[f.resolve()] = links
    if len(pages) != 8:
        raise ValueError('Expected seven manuals and the index')
    for path, links in pages.items():
        for url in links.urls:
            parts = urlsplit(url)
            if parts.scheme in ('https', 'data'):
                continue
            file = (path.parent/unquote(parts.path)).resolve() if parts.path else path
            if not file.is_file() or ROOT not in file.parents:
                raise FileNotFoundError((path, url))
            if parts.fragment and parts.fragment not in pages[file].ids:
                raise ValueError((path, url))
    print(len(pages), 'pages;', sum(len(p.urls) for p in pages.values()), 'links checked')


def files_for_zip():
    for file in ROOT.rglob('*'):
        if file.is_file() and not file.is_symlink() and file.suffix in {
                '.stl', '.png', '.html', '.blend', '.mp4', '.webm', '.csv', '.json', '.py',
                '.js', '.css', '.txt', '.zip'} and not file.name.startswith('.'):
            yield file


def check_archive(path, expected):
    with ZipFile(path) as z:
        if set(z.namelist()) != set(expected) or z.testzip() is not None:
            raise ValueError('Archive mismatch: '+str(path))


def release():
    counts = [0, 0, 0]
    for number, key in enumerate(KITS, 1):
        folder = ROOT/key
        data = json.loads((folder/'assembly.json').read_text())
        parts = data['parts']
        files = sorted((folder/'STL').glob('*.stl'))
        if {p.stem for p in files} != set(parts):
            raise ValueError(f'Unexpected print inventory for {key}')
        for path in files+[ROOT/'00_fit.stl']:
            s = trimesh.load_mesh(path)
            if not s.is_volume or s.body_count != 1 or s.area_faces.min() <= 0 or abs(s.bounds[0, 2]) > .001:
                raise ValueError(path)
        if not re.search(r'^KIT = '+str(number)+r'$', (folder/'main.py').read_text(), re.M):
            raise ValueError('Wrong board image: '+key)
        counts[0] += len(files)
        counts[1] += sum(v['count'] for v in parts.values())
        counts[2] += sum(v[1] for v in data['sweeps'])
        package = [folder/'打印清单.csv', ROOT/'00_fit.stl', *files]
        with ZipFile(folder/'STL.zip', 'w', ZIP_DEFLATED) as z:
            for f in package:
                z.write(f, f.name)
        check_archive(folder/'STL.zip', [f.name for f in package])
    check_links()
    path = ROOT.parent/'PawLab.zip'
    files = sorted(files_for_zip())
    with ZipFile(path, 'w', ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, f.relative_to(ROOT.parent))
    check_archive(path, [str(f.relative_to(ROOT.parent)) for f in files])
    print('STL variants / prints / poses:', counts, 'archive:', len(files), 'files', path.stat().st_size, 'bytes')


if __name__ == '__main__':
    release()
