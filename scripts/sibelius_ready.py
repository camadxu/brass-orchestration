#!/usr/bin/env python3
"""Check that every part carries an instrument Sibelius can match on import.

Sibelius maps the instrument definitions of a MusicXML file onto its own
instruments by description; without an exact match it copies the nearest
candidate and adds the "MusicXML" suffix, so the sound is not what the part
says. A printed <part-name> alone ("Туба", "Бас-тромбон 1") is not enough.

Without options the check reports each part and exits 1 when something is not OK.
--write OUT copies the score to a new file, adding the missing
<score-instrument>/<midi-instrument> for parts whose name the dictionary
resolves. The master is never touched, notes are never touched, existing
definitions are kept, and unresolved names are listed, not guessed. The copy
is then checked again: exit 0 only when nothing is NOT OK, UNRESOLVED or
PRESERVED INCOMPLETE, so check the copy itself before handing it over.

Usage:
  sibelius_ready.py score.musicxml
  sibelius_ready.py score.musicxml --write sibelius-copy.musicxml
"""
import argparse
import os
import re
import sys
import xml.etree.ElementTree as ET

from validate_brass import ALIASES, classify

# kind -> what Sibelius and General MIDI know it as.
# trans: <transpose><chromatic> = sounding minus written.
KINDS = {
    'trumpet':       dict(name='Trumpet in Bb', abbr='Tpt', sound='brass.trumpet.bflat', gm=56, trans=-2),
    'cornet':        dict(name='Cornet in Bb', abbr='Cnt', sound='brass.cornet', gm=56, trans=-2),
    'flugel':        dict(name='Flugelhorn', abbr='Flgh', sound='brass.flugelhorn', gm=56, trans=-2),
    'soprano':       dict(name='Soprano Cornet', abbr='Sopr', sound='brass.cornet.soprano', gm=56, trans=3),
    'horn':          dict(name='Horn in F', abbr='Hn', sound='brass.french-horn', gm=60, trans=-7),
    'alto horn':     dict(name='Alto Horn in Eb', abbr='Alt Hn', sound='brass.alto-horn', gm=60, trans=-4),
    'trombone':      dict(name='Trombone', abbr='Tbn', sound='brass.trombone', gm=57, trans=0),
    'bass trombone': dict(name='Bass Trombone', abbr='B Tbn', sound='brass.trombone.bass', gm=57, trans=0),
    'euphonium':     dict(name='Euphonium', abbr='Euph', sound='brass.euphonium', gm=58, trans=0),
    'baritone':      dict(name='Baritone', abbr='Bar', sound='brass.baritone-horn', gm=58, trans=0),
    'tuba':          dict(name='Tuba', abbr='Tba', sound='brass.tuba', gm=58, trans=0),
}
EXTRA_ALIASES = {'alto horn': 'alto horn', 'alt horn': 'alto horn', 'альтгорн': 'alto horn',
                 'tenor horn': 'alto horn'}
GM_DRUM_CHANNEL = 10


def kind_of(name, instruments):
    kind = classify(name, instruments)
    if kind:
        return kind
    hay = ' '.join([name] + list(instruments)).lower()
    for a, k in EXTRA_ALIASES.items():
        if a in hay:
            return k
    return None


def instrument_xml(pid, kind, channel):
    k = KINDS[kind]
    return (f'<score-instrument id="{pid}-I1">'
            f'<instrument-name>{k["name"]}</instrument-name>'
            f'<instrument-abbreviation>{k["abbr"]}</instrument-abbreviation>'
            f'<instrument-sound>{k["sound"]}</instrument-sound>'
            f'</score-instrument>'
            f'<midi-instrument id="{pid}-I1">'
            f'<midi-channel>{channel}</midi-channel>'
            f'<midi-program>{k["gm"]}</midi-program>'
            '<volume>80</volume><pan>0</pan>'
            f'</midi-instrument>')


def part_transpose(part_el):
    for t in part_el.iter('transpose'):
        c = t.findtext('chromatic')
        return int(c) if c is not None else 0
    return None


def inspect(path):
    """One dict per score-part, in part-list order."""
    root = ET.parse(path).getroot()
    parts = {p.get('id'): p for p in root.iter('part')}
    rows = []
    for sp in root.iter('score-part'):
        pid = sp.get('id')
        name = (sp.findtext('part-name') or '').strip()
        instr = [n.text.strip() for n in sp.iter('instrument-name') if n.text]
        si = sp.find('score-instrument')
        kind = kind_of(name, instr)
        trans = part_transpose(parts[pid]) if pid in parts else None
        problems = []
        if si is None or not instr:
            problems.append('no instrument identity: only the printed part-name')
        if kind is None:
            problems.append('name not in the dictionary')
        elif trans is not None and (trans - KINDS[kind]['trans']) % 12:
            problems.append(f'transpose {trans} does not fit "{KINDS[kind]["name"]}" '
                            f'(expected {KINDS[kind]["trans"]})')
        notes = []
        if pid in parts:
            notes = list(parts[pid].iter('note'))
        unpitched = any(n.find('unpitched') is not None for n in notes)
        if unpitched:
            if sp.find('midi-instrument/midi-unpitched') is None:
                problems.append('unpitched part without midi-unpitched')
        else:
            if si is not None and si.find('instrument-sound') is None:
                problems.append('no instrument-sound')
            if sp.find('midi-instrument/midi-program') is None:
                problems.append('no midi-program')
        sound = si.findtext('instrument-sound', '').strip() if si is not None else ''
        program = sp.findtext('midi-instrument/midi-program', '').strip()
        rows.append(dict(pid=pid, name=name, kind=kind, trans=trans, problems=problems,
                         has_score_instrument=si is not None,
                         instrument=instr[0] if instr else '', sound=sound, program=program))
    return rows


def write_copy(src, dest):
    """Add the missing instrument blocks by text surgery inside each score-part."""
    with open(src, encoding='utf-8', newline='') as f:
        text = f.read()
    rows = {r['pid']: r for r in inspect(src)}
    pattern = re.compile(r'<score-part\b[^>]*>(.*?)</score-part>', re.S)

    def ids(m):
        return re.search(r'\bid="([^"]*)"', m.group(0)).group(1)

    found = [ids(m) for m in pattern.finditer(text)]
    if len(found) != len(set(found)) or set(found) != set(rows):
        raise SystemExit('score-part elements do not match the parsed part-list; write nothing')

    channel = 0
    added = []

    def patch(m):
        nonlocal channel
        pid, body = ids(m), m.group(1)
        r = rows[pid]
        if r['kind'] is None:
            return m.group(0)
        if '<score-instrument' not in body:
            channel += 1
            if channel == GM_DRUM_CHANNEL:
                channel += 1
            block = instrument_xml(pid, r['kind'], channel)
            added.append(f'{r["name"]}: instrument {KINDS[r["kind"]]["name"]}')
        elif '<midi-instrument' not in body:
            sid = re.search(r'<score-instrument\b[^>]*\bid="([^"]*)"', body).group(1)
            channel += 1
            if channel == GM_DRUM_CHANNEL:
                channel += 1
            block = (f'<midi-instrument id="{sid}"><midi-channel>{channel}</midi-channel>'
                     f'<midi-program>{KINDS[r["kind"]]["gm"]}</midi-program>'
                     '<volume>80</volume><pan>0</pan></midi-instrument>')
            added.append(f'{r["name"]}: MIDI program for {sid}')
        else:
            return m.group(0)
        return m.group(0)[:m.start(1) - m.start()] + body + block + '</score-part>'

    out = pattern.sub(patch, text)
    with open(dest, 'w', encoding='utf-8', newline='') as f:
        f.write(out)
    return added, [r['name'] for r in rows.values() if r['kind'] is None]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('score')
    ap.add_argument('--write', metavar='OUT', default=None)
    a = ap.parse_args()

    if a.write:
        # Windows names a file regardless of case: compare identity, not spelling.
        if (os.path.normcase(os.path.abspath(a.write)) == os.path.normcase(os.path.abspath(a.score))
                or (os.path.exists(a.write) and os.path.samefile(a.write, a.score))):
            raise SystemExit('--write must name a new file, not the master')
        os.makedirs(os.path.dirname(os.path.abspath(a.write)), exist_ok=True)
        source_rows = {r['pid']: r for r in inspect(a.score)}
        added, unknown = write_copy(a.score, a.write)
        for line in added:
            print(f'added  {line}')
        for name in unknown:
            print(f'UNRESOLVED  {name}: not in the dictionary, left as is')
        bad_rows = [r for r in inspect(a.write) if r['problems']]
        for r in bad_rows:
            if source_rows[r['pid']]['has_score_instrument']:
                print(f'PRESERVED INCOMPLETE  {r["name"]}: ' + '; '.join(r['problems']))
        print(f'written: {a.write}; master untouched')
        return 1 if bad_rows else 0

    rows = inspect(a.score)
    bad = 0
    for r in rows:
        status = 'OK' if not r['problems'] else 'NOT OK'
        bad += bool(r['problems'])
        line = (f'{r["pid"]:>5}  {status:6}  {r["name"]}  '
                f'instrument-name={r["instrument"] or "-"}  '
                f'instrument-sound={r["sound"] or "-"}  '
                f'midi-program={r["program"] or "-"}  transpose={r["trans"]}')
        for p in r['problems']:
            line += f'\n            {p}'
        print(line)
    print(f'parts: {len(rows)}, not ok: {bad}')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
