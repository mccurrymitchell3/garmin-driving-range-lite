"""Optional SDK 9.2 IQ metadata inspection using a 7z-capable tar (macOS bsdtar).

This checks exported metadata and debug class tables, not bytecode semantics,
signatures, runtime behavior, or correspondence to the current source commit.
No archive members are extracted to disk and no signing key is read.
"""
import argparse
from pathlib import Path, PurePosixPath
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET

from .validate import Invalid, NS, ROOT, require, validate


def inspect(package, variant, contract, read, members):
    spec = contract['variants'][variant]
    tree = ET.fromstring(read('manifest.xml'))
    apps = tree.findall('iq:application', NS)
    require(len(apps) == 1, 'Package must have one application')
    app = apps[0]
    require(uuid.UUID(app.get('id', '')) == uuid.UUID(spec['application_id']),
            'Package application ID differs from contract')
    perms = [p.get('id') for p in app.findall('iq:permissions/iq:uses-permission', NS)]
    require(set(perms) == set(spec['permissions']) and len(perms) == len(set(perms)),
            'Package permissions differ from contract')
    products = app.findall('iq:products/iq:product', NS)
    require(products, 'Package has no products')
    expected = spec['diagnostics_class']
    other = contract['variants']['beta' if variant == 'prod' else 'prod']['diagnostics_class']
    for product in products:
        filename = product.get('filename', '')
        path = PurePosixPath(filename)
        require(filename and not path.is_absolute() and '..' not in path.parts,
                'Unsupported package program path')
        require(filename in members, f'Missing compiled program: {filename}')
        debug = str(path.parent / 'debug.xml')
        require(debug in members, f'Missing {debug}; cannot verify diagnostic class metadata')
        info = ET.fromstring(read(debug))
        classes = {e.get('symbolId') for e in info.iter('dataEntry') if e.get('type') == 'class'}
        require(expected in classes and other not in classes,
                f'{debug}: expected only {expected}, not {other}')
    return len(products)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('--variant', choices=('prod', 'beta'), required=True)
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args(argv)
    try:
        contract = validate(args.root)
        package = str(args.package.resolve())
        def tar(*flags):
            result = subprocess.run(['tar', *flags], capture_output=True, check=True, timeout=60)
            return result.stdout
        members = tar('-tf', package).decode().splitlines()
        require(len(members) == len(set(members)), 'Duplicate archive members')
        count = inspect(package, args.variant, contract,
                        lambda name: tar('-xOf', package, '--', name), set(members))
    except (Invalid, OSError, ValueError, KeyError, ET.ParseError, subprocess.SubprocessError) as exc:
        print(f'IQ inspection FAILED: {exc}. Requires tar with 7z support and SDK debug metadata.', file=sys.stderr)
        return 1
    print(f'IQ metadata passed: {args.variant}, {count} compiled products. '
          'Not a bytecode, signature, or runtime verification.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
