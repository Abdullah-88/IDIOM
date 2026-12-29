"""Configure the public GitHub star badge without storing a star count."""
from pathlib import Path
import re
import sys

def configure(text, repo):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+',repo) or repo.split('/')[1] in {'.','..'}:
        raise ValueError('Expected OWNER/REPOSITORY')
    start, end = '<!-- idiom-stars -->', '<!-- /idiom-stars -->'
    if text.count(start)!=1 or text.count(end)!=1 or text.index(start)>text.index(end):
        raise ValueError('Missing or ambiguous star badge markers')
    image = f'https://img.shields.io/github/stars/{repo}?style=social'
    link = f'https://github.com/{repo}/stargazers'
    return text.split(start)[0]+start+f'\n[![GitHub stars]({image})]({link})\n'+end+text.split(end)[1]

if __name__ == '__main__':
    if len(sys.argv)!=2:
        sys.exit('Usage: python3 scripts/stars.py OWNER/REPOSITORY')
    path = Path(__file__).resolve().parents[1]/'README.md'
    original = path.read_text()
    updated = configure(original,sys.argv[1])
    if updated != original:
        path.write_text(updated)
