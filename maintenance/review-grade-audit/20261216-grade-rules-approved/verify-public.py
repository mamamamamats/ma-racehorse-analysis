"""Compare public ZIP before/after; zero DB reads."""
from pathlib import Path
import json, zipfile, subprocess, io, hashlib

O = Path(__file__).parent
ROOT = O.parents[2]
plan = json.loads((O / 'plan.json').read_text())
oldbytes = subprocess.check_output(['git', 'show', plan['sourceCommit'] + ':keiba-data.json.zip'], cwd=ROOT)
def unpack(blob):
    z = zipfile.ZipFile(io.BytesIO(blob))
    return json.loads(z.read(z.namelist()[0]))
before = unpack(oldbytes)
after = unpack((ROOT / 'keiba-data.json.zip').read_bytes())
assert before['raceDays'] == after['raceDays']
assert before['memos'] == after['memos']
assert before['exportedAt'] == after['exportedAt']
old = {h['name']: h for h in before['horses']}
allowed = {u['id']: u for u in plan['updates']}
changed = 0
for horse in after['horses']:
    original = old[horse['name']]
    assert len(horse['races']) == len(original['races'])
    for a, b in zip(original['races'], horse['races']):
        assert {k:v for k,v in a.items() if k != 'eval'} == {k:v for k,v in b.items() if k != 'eval'}
        if a.get('eval') != b.get('eval'):
            key = json.dumps([horse['name'], a.get('name',''), a.get('track',''), a.get('comment','')], ensure_ascii=False, separators=(',',':'))
            cid = 'RG-' + hashlib.sha256(key.encode()).hexdigest()[:12]
            assert cid in allowed and a['eval'] == 'S' and b['eval'] == allowed[cid]['proposedGrade']
            changed += 1
    strip = lambda h: {k:v for k,v in h.items() if k not in ['races','archiveUpdatedAt','_publicSnapshotAt']}
    assert strip(horse) == strip(original)
assert changed == 1256
(O / 'json-verification.json').write_text(json.dumps({'passed':True, 'gradeChangesVerified':changed, 'nonEvalPublicReviewDifferences':0, 'horseOtherFieldDifferencesExceptSnapshotTimes':0, 'dbReads':0}, indent=2) + '\n')
print('Public JSON grade and preservation checks passed:', changed)
