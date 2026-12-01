import json
from pathlib import Path
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/"station"))
import publisher as app
cfg=json.loads((root/"station/episode.example.json").read_text())
cfg.update(project=str(root/"examples/radio-check/project.json"),script=str(root/"examples/radio-check/script.txt"),
           date=(datetime.now(timezone.utc)+timedelta(days=1)).date().isoformat())
with tempfile.TemporaryDirectory() as tmp:
    home=Path(tmp)
    manifest=home/'episode.json'
    manifest.write_text(json.dumps(cfg))
    db=app.database(home)
    eid=app.prepare(db,home,manifest)
    with patch.object(app,"buffer",side_effect=AssertionError("unexpected request")),patch.object(app,"media_url",side_effect=AssertionError("unexpected upload")):
        app.tick(db,home)
    accounts=[dict(id=i,service=s,type='business',displayName='Test '+s,isQueuePaused=False) for s,i in cfg['channels'].items()]
    with patch.object(app,"channels",return_value=accounts),patch.object(sys.stdin,"isatty",return_value=True),patch("builtins.input",return_value="NO"):
        try: app.approve(db,home,eid)
        except ValueError: pass
        else: raise AssertionError("incorrect confirmation approved")
    assert not db.execute("select approved from episodes").fetchone()[0]
    with patch.object(app,"channels",return_value=accounts),patch.object(sys.stdin,"isatty",return_value=True),patch("builtins.input",return_value="APPROVE "+eid[:12]):
        app.approve(db,home,eid)
    calls=[]
    def network(query,variables):
        post=variables['input']; calls.append(post)
        if post['channelId']==cfg['channels']['tiktok']:raise TimeoutError("simulated lost response")
        return {'createPost':{'__typename':'PostActionSuccess','post':{'id':'example-'+post['channelId'],'status':'scheduled'}}}
    with patch.object(app,'media_url',return_value='https://test.invalid/example.mp4'),patch.object(app,'buffer',side_effect=network):
        try:app.tick(db,home)
        except ValueError as e:assert 'lost response' in str(e)
        app.tick(db,home)
    assert len(calls)==3
    assert [p for p in calls if p['metadata'].get('instagram')][0]['metadata']['instagram']['type']=='reel'
    assert dict(db.execute('select service,state from deliveries'))=={'instagram':'scheduled','youtube':'scheduled','tiktok':'verify'}
    for month,offset in [(1,-5),(7,-4)]:
        for hour in [9,18]:
            t=datetime(2027,month,5,hour,tzinfo=app.ZoneInfo("America/New_York"))
            assert t.astimezone(timezone.utc).hour==hour-offset
    db.close()
    print("PASS: real captioned render; approval denial and acceptance; two seasonal offsets; three simulated platform submissions; no repeat after partial failure.")
