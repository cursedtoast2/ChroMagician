"""Build the native Chromatic flashing tools and a matching source archive."""
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile

here = Path(__file__).resolve().parent
arch = platform.machine()
if platform.system() != 'Darwin' or arch not in ('arm64', 'x86_64'):
    raise SystemExit('Build these tools on an Apple silicon or Intel Mac.')

# Use the same loader revision and esptool version as the Linux bundle.
inputs = json.loads((here / 'linux/inputs.json').read_text())
version = inputs['esptool']['version']
esp_arch = 'arm64' if arch == 'arm64' else 'amd64'
inputs['esptool'] = {
    'version': version,
    'url': f'https://github.com/espressif/esptool/releases/download/v{version}/esptool-v{version}-macos-{esp_arch}.tar.gz',
    'sha256': {
        'arm64': 'b3ec710bcae20e93eaa18af4c50084feda8bdbbfd0b5d165b956a29f7c6ff8c3',
        'amd64': 'c884e37652ee7057ae905eadd108383b608cda8bc5ab03369156802cdf1128df',
    }[esp_arch],
}
inputs['libusb'] = {
    'version': '1.0.30',
    'url': 'https://github.com/libusb/libusb/releases/download/v1.0.30/libusb-1.0.30.tar.bz2',
    'sha256': 'fea36f34f9156400209595e300840767ab1a385ede1dc7ee893015aea9c6dbaf',
}

cache = here.parent / '.dart_tool'
output = cache / f'macos-tools-{arch}'
downloads = cache / 'macos-downloads'
downloads.mkdir(parents=True, exist_ok=True)
sources = cache / 'ChroMagician-macos-tools-sources.tar.gz'
os.environ['MACOSX_DEPLOYMENT_TARGET'] = '12.0'


def run(*command, cwd=None):
    subprocess.run(command, cwd=cwd, check=True)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(work):
    package = work / 'firmware'
    tools = package / 'tools'
    licenses = package / 'licenses'
    tools.mkdir(parents=True)
    licenses.mkdir()
    source_dir = work / 'sources'
    source_dir.mkdir()
    shutil.copy2(__file__, source_dir)
    (source_dir / 'linux').mkdir()
    shutil.copy2(here / 'linux/inputs.json', source_dir / 'linux')

    for name, data in inputs.items():
        archive = downloads / data['url'].split('/')[-1]
        if not archive.exists() or digest(archive) != data['sha256']:
            incoming = archive.with_suffix('.incoming')
            run('curl', '-fsSL', '--retry', '3', data['url'], '-o', incoming)
            if digest(incoming) != data['sha256']:
                raise SystemExit(f'Invalid SHA-256 for {name}')
            incoming.replace(archive)
        run('tar', '-xf', archive, '-C', work)
        if name != 'esptool':
            extension = '.tar.bz2' if name == 'libusb' else '.tar.gz'
            shutil.copy2(archive, source_dir / (name + extension))

    esp = work / f'esptool-macos-{esp_arch}'
    shutil.copy2(esp / 'esptool', tools)
    shutil.copy2(esp / 'LICENSE', licenses / 'esptool.txt')
    for notice in (work / f'esptool-{version}/esptool/targets/stub_flasher/2').glob('LICENSE*'):
        shutil.copy2(notice, licenses / ('stub-' + notice.name))

    usb = work / ('libusb-' + inputs['libusb']['version'])
    run('./configure', '--disable-static', '--prefix=/usr/local', cwd=usb)
    run('make', '-j4', 'install', f'DESTDIR={work}/stage', cwd=usb)
    prefix = work / 'stage/usr/local'
    dylib = 'libusb-1.0.0.dylib'
    shutil.copy2(prefix / 'lib' / dylib, tools)
    shutil.copy2(usb / 'COPYING', licenses / 'libusb.txt')
    # Link against a relocatable install name so Finder launches need no PATH or Homebrew.
    run('install_name_tool', '-id', '@loader_path/' + dylib, tools / dylib)
    run('codesign', '--force', '--sign', '-', tools / dylib)

    loader = work / ('openFPGALoader-' + inputs['openFPGALoader']['revision'])
    run('cmake', '-S', loader, '-B', work / 'build', '-DCMAKE_BUILD_TYPE=Release',
        '-DUSE_PKGCONFIG=OFF', '-DENABLE_CABLE_ALL=OFF', '-DENABLE_GOWIN_GWU2X=ON',
        '-DENABLE_VENDORS_ALL=OFF', '-DENABLE_GOWIN_SUPPORT=ON',
        f'-DLIBUSB_INCLUDE_DIRS={prefix}/include/libusb-1.0', f'-DLIBUSB_LIBRARIES={tools / dylib}')
    run('cmake', '--build', work / 'build', '--target', 'openFPGALoader', '--parallel', '4')
    shutil.copy2(work / 'build/openFPGALoader', tools)
    shutil.copy2(loader / 'LICENSE', licenses / 'openFPGALoader.txt')
    run('codesign', '--force', '--sign', '-', tools / 'openFPGALoader')
    (package / 'manifest.json').write_text(json.dumps({
        'schema_version': 1, 'portable_tools': True,
        'tools': {name: ['tools/' + name] for name in ('esptool', 'openFPGALoader')},
        'versions': {key: inputs[key] for key in ('esptool', 'openFPGALoader')},
        'libraries': [inputs['libusb']],
    }, indent=2) + '\n')
    run('tar', '-czf', sources, '-C', work, 'sources')
    if output.exists():
        shutil.rmtree(output)
    shutil.move(package, output)


key = hashlib.sha256(Path(__file__).read_bytes() + json.dumps(inputs).encode()).hexdigest()
stamp = output / 'packaging.json'
saved = json.loads(stamp.read_text()) if stamp.exists() else {}
if not (saved.get('key') == key and sources.exists() and digest(sources) == saved['source_sha256']
        and all((output / f).is_file() and digest(output / f) == sha for f, sha in saved['files'].items())):
    # Autotools does not support spaces in build paths.
    with tempfile.TemporaryDirectory() as tmp:
        build(Path(tmp))
    files = {str(f.relative_to(output)): digest(f) for f in output.rglob('*') if f.is_file()}
    stamp.write_text(json.dumps({'key': key, 'source_sha256': digest(sources), 'files': files}))
run(output / 'tools/esptool', 'version')
run(output / 'tools/openFPGALoader', '--version')
