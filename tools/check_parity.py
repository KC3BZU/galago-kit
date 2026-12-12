#!/usr/bin/env python3
"""Check that an app's own copy of providers.py and pricing.py matches galago-kit.

  python tools/check_parity.py PATH/TO/app [PATH/TO/other/app ...]

Compares the code only: module docstrings and comments are ignored, everything else (every
statement, name, constant and default) must be the same. Exits 1 and names the first
difference when a copy has drifted, 2 when a file is missing.
"""
import ast
import difflib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PACKAGE = os.path.join(HERE, '..', 'src', 'galago_kit')
MODULES = ('providers.py', 'pricing.py')


def code(path):
    """The module's code as text, without its docstring or comments."""
    with open(path, encoding='utf-8') as f:
        tree = ast.parse(f.read(), filename=path)
    body = tree.body
    if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], 'value', None),
                                                             ast.Constant) \
            and isinstance(body[0].value.value, str):
        body = body[1:]
    return ast.unparse(ast.Module(body=body, type_ignores=[]))


def compare(app_dir):
    """A list of problems for one app directory; empty when every module matches."""
    problems = []
    for name in MODULES:
        theirs, ours = os.path.join(app_dir, name), os.path.join(PACKAGE, name)
        if not os.path.exists(theirs):
            problems.append(f'{theirs}: missing')
            continue
        a, b = code(theirs).splitlines(), code(ours).splitlines()
        if a != b:
            diff = list(difflib.unified_diff(a, b, theirs, f'galago_kit/{name}', lineterm='', n=1))
            problems.append(f'{theirs}: differs from galago_kit/{name}\n' + '\n'.join(diff[:40]))
    return problems


def main(argv):
    if not argv:
        print(__doc__.strip())
        return 2
    status = 0
    for app_dir in argv:
        problems = compare(app_dir)
        if problems:
            status = max(status, 2 if all(p.endswith(': missing') for p in problems) else 1)
            print('\n'.join(problems))
        else:
            print(f'{app_dir}: providers.py and pricing.py match galago-kit')
    return status


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
