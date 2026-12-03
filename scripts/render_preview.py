#!/usr/bin/env python3
"""Render a MusicXML score to SVG/PNG pages for the agent's own visual check.

Replaces the background score-editor export: Verovio reads the file and draws,
it never writes back. The pages are a preview, not print — engraving, page
turns and sound stay with the owner's editor.

Input is an uncompressed partwise MusicXML, the same as validate_brass.py and
check_rhythm.py take. Unpack an MXL by META-INF/container.xml first.

Usage:
  render_preview.py score.musicxml [--out DIR] [--pages 1-3,7] [--part P10]
                                  [--zoom 2] [--svg-only]

PNG needs Playwright's Chromium; without it the SVGs are still written and the
exit code is 2. Pages of earlier runs are removed from the output directory
first. One page holds what Verovio lays out, not a printed page.
"""
import argparse
import glob
import os
import subprocess
import sys
import xml.etree.ElementTree as ET

ZOOM_DEFAULT = 2.0


def out_default(score):
    return os.path.splitext(score)[0] + '.preview'


def extract_part(score, part_id, outdir):
    """One part of the score through split_part.py, for a bar-level check."""
    dest = os.path.join(outdir, f'part-{part_id}.musicxml')
    r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                      'split_part.py'), score, part_id, dest],
                       capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr.strip() or f'part {part_id} not found')
    return dest


def parse_pages(spec):
    pages = set()
    for chunk in filter(None, (s.strip() for s in spec.split(','))):
        if '-' in chunk:
            a, b = (int(x) for x in chunk.split('-', 1))
            pages.update(range(a, b + 1))
        else:
            pages.add(int(chunk))
    return sorted(pages)


def clear_stale(outdir):
    """Drop pages of earlier runs, so nothing in the directory looks fresher than it is."""
    stale = glob.glob(os.path.join(outdir, 'page-[0-9][0-9].svg')) +         glob.glob(os.path.join(outdir, 'page-[0-9][0-9].png'))
    for old in stale:
        os.remove(old)
    return len(stale)


def render_svg(score, outdir):
    try:
        import verovio
    except ImportError:
        raise SystemExit('VEROVIO MISSING: no visual check possible; hand the MusicXML over as '
                         'visually unverified (pip install verovio==6.4.1)')
    tk = verovio.toolkit()
    tk.setOptions({'pageWidth': 2100, 'pageHeight': 2970, 'scale': 40,
                   'adjustPageHeight': True, 'footer': 'none', 'header': 'none'})
    if not tk.loadFile(score):
        raise SystemExit(f'verovio could not load {score}')
    made = []
    for page in range(1, tk.getPageCount() + 1):
        dest = os.path.join(outdir, f'page-{page:02d}.svg')
        with open(dest, 'w', encoding='utf-8') as f:
            f.write(tk.renderToSVG(page))
        made.append(dest)
    return made


def chromium():
    candidates = sorted(glob.glob(os.path.expandvars(
        r'%LOCALAPPDATA%\ms-playwright\chromium-*\chrome-win64\chrome.exe')), reverse=True)
    return candidates[0] if candidates else None


def rasterize(svgs, zoom):
    from playwright.sync_api import sync_playwright
    args = []
    exe = chromium()
    if exe:
        args = ['--no-proxy-server']
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=exe, args=args)
        try:
            page = browser.new_page()
            made = []
            for svg in svgs:
                svg_text = open(svg, encoding='utf-8').read()
                width = float(ET.fromstring(svg_text).get('width')[:-2])
                page.set_viewport_size({'width': int(width * zoom), 'height': 400})
                page.set_content('<body style="margin:0;background:#fff">' + svg_text + '</body>')
                dest = svg[:-4] + '.png'
                page.screenshot(path=dest, full_page=True)
                made.append(dest)
            return made
        finally:
            browser.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('score')
    ap.add_argument('--out', default=None)
    ap.add_argument('--pages', default=None, help='e.g. 1-3,7; default all pages')
    ap.add_argument('--part', default=None, help='render only this score-part id')
    ap.add_argument('--zoom', type=float, default=ZOOM_DEFAULT)
    ap.add_argument('--svg-only', action='store_true')
    a = ap.parse_args()

    outdir = a.out or out_default(a.score)
    os.makedirs(outdir, exist_ok=True)
    clear_stale(outdir)
    score = extract_part(a.score, a.part, outdir) if a.part else a.score
    all_svgs = render_svg(score, outdir)
    svgs = all_svgs
    if a.pages:
        wanted = parse_pages(a.pages)
        missing = [p for p in wanted if p > len(all_svgs)]
        if missing:
            raise SystemExit(f'page(s) {missing} beyond the {len(all_svgs)} rendered')
        svgs = [all_svgs[p - 1] for p in wanted]
    for s in svgs:
        print(s)
    print(f'pages: {len(all_svgs)} rendered, {len(svgs)} selected')
    if a.svg_only:
        return 0
    try:
        for s in rasterize(svgs, a.zoom):
            print(s)
    except Exception as e:  # no browser on this host: SVGs stand, say so
        print(f'PNG SKIPPED: {type(e).__name__}: {e}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
