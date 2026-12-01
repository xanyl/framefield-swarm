"""Approval-gated episode scheduling for Instagram Reels, YouTube Shorts and TikTok."""
import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "swarm" / "scripts"
sys.path.insert(0, str(SCRIPTS))
SERVICES = ("instagram", "youtube", "tiktok")
CREATE = """mutation Schedule($input: CreatePostInput!) {createPost(input:$input) {
__typename ... on PostActionSuccess {post {id status}} ... on MutationError {message}}}"""
READ = """query Status($input: PostInput!) {post(input:$input) {id status channelId dueAt}}"""


def fingerprint(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def filehash(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def buffer(query, variables=None):
    data = json.dumps({"query":query, "variables":variables or {}}).encode()
    req = urllib.request.Request("https://api.buffer.com", data, headers={
        "Content-Type":"application/json", "Authorization":"Bearer " + os.environ["BUFFER_API_KEY"]})
    with urllib.request.urlopen(req, timeout=45) as response:
        result = json.load(response)
    if result.get("errors"):
        raise ValueError("Buffer GraphQL error: " + result["errors"][0]["message"])
    return result["data"]


def channels(org):
    return buffer("query { channels(input:{organizationId:"+json.dumps(org)+
                  "}) {id displayName service type isQueuePaused} }")["channels"]


def media_url(path, digest):
    import boto3
    from botocore.config import Config
    account = os.environ["R2_ACCOUNT_ID"]
    if len(account) != 32 or any(c not in "0123456789abcdef" for c in account):
        raise ValueError("Invalid R2_ACCOUNT_ID.")
    client = boto3.client("s3", endpoint_url=f"https://{account}.r2.cloudflarestorage.com",
                          region_name="auto", config=Config(signature_version="s3v4"),
                          aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
                          aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"])
    params = {"Bucket":os.environ["R2_BUCKET"], "Key":f"episodes/{digest}.mp4"}
    # Verify and upload the same bytes. These shorts are limited to 100 MiB.
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("The reviewed video changed. Prepare a fresh review.")
    client.put_object(**params, Body=data, ContentType="video/mp4")
    return client.generate_presigned_url("get_object", Params=params, ExpiresIn=604800)


def database(home):
    home.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(home/"station.db", timeout=30)
    db.row_factory = sqlite3.Row
    db.executescript("""
      CREATE TABLE IF NOT EXISTS episodes (
        id TEXT PRIMARY KEY, due TEXT NOT NULL, movie TEXT NOT NULL, spec TEXT NOT NULL,
        approved INTEGER NOT NULL DEFAULT 0);
      CREATE TABLE IF NOT EXISTS deliveries (
        episode TEXT, service TEXT, state TEXT, post_id TEXT, PRIMARY KEY(episode, service));
      CREATE UNIQUE INDEX IF NOT EXISTS slot ON episodes(due) WHERE approved=1;
      CREATE UNIQUE INDEX IF NOT EXISTS repeat_movie ON episodes(movie) WHERE approved=1;
    """)
    return db


def prepare(db, home, manifest):
    cfg = json.loads(manifest.read_text(encoding="utf-8-sig"))
    if cfg["time"] not in ("09:00","18:00"):
        raise ValueError("Select 09:00 or 18:00 Eastern.")
    eastern = datetime.fromisoformat(cfg["date"]+"T"+cfg["time"]).replace(tzinfo=ZoneInfo("America/New_York"))
    due = eastern.astimezone(timezone.utc).isoformat()
    if eastern <= datetime.now(timezone.utc):
        raise ValueError("Choose a future slot.")
    if not cfg["title"].strip() or len(cfg["title"]) > 100:
        raise ValueError("YouTube title must contain 1–100 characters.")
    if type(cfg["made_for_kids"]) is not bool or type(cfg["ai_generated"]) is not bool:
        raise ValueError("Set the audience and AI disclosure booleans for this episode.")
    ids = cfg["channels"]
    if set(ids) != set(SERVICES) or len(set(ids.values())) != 3 or not all(isinstance(i,str) and i.strip() for i in ids.values()):
        raise ValueError("Choose three distinct channel IDs.")
    if set(cfg["copy"]) != set(SERVICES) or not all(isinstance(t,str) and t.strip() for t in cfg["copy"].values()):
        raise ValueError("Enter the posting text for each channel.")
    project = (manifest.parent/cfg["project"]).resolve()
    timeline = json.loads(project.read_text(encoding="utf-8"))
    from captions import load_srt
    cues = load_srt(project.parent/timeline["captions"]).cues
    script = (manifest.parent/cfg["script"]).read_text(encoding="utf-8-sig")
    if script.split() != " ".join(c.text for c in cues).split():
        raise ValueError("Subtitles differ from the selected script.")
    with tempfile.TemporaryDirectory(dir=home) as tmp:
        stage = Path(tmp)/"review"
        stage.mkdir()
        movie = stage/"film.mp4"
        result = subprocess.run([sys.executable,str(SCRIPTS/"swarm.py"),"pipeline",str(project),
                                 "-o",str(movie),"--jobs","2"],capture_output=True,text=True,check=True)
        qa = json.loads(result.stdout)
        if (qa["width"]*16 != qa["height"]*9 or qa["video_codec"]!="h264" or qa["audio_codecs"]!=["aac"]
            or not 3 <= qa["video_seconds"] <= 180 or cues[-1].end > qa["video_seconds"]+0.001
            or movie.stat().st_size > 100*1024**2):
            raise ValueError("Use a captioned 9:16 H.264/AAC short, 3–180 seconds, up to 100 MiB.")
        volume = subprocess.run([os.environ.get("FFMPEG","ffmpeg"),"-hide_banner","-nostats","-i",str(movie),
                                 "-af","volumedetect","-f","null","-"],capture_output=True,text=True,check=True)
        import re
        peak = re.search(r"max_volume: ([-.\d]+) dB", volume.stderr)
        if not peak or float(peak[1]) <= -75:
            raise ValueError("The soundtrack is silent or near silent.")
        digest = filehash(movie)
        spec = {k:cfg[k] for k in ("title","channels","copy","made_for_kids","ai_generated","organization")}
        spec.update(eastern=eastern.isoformat(), due=due, movie=digest)
        identity = fingerprint(spec)
        dest = home/identity
        if not dest.exists():
            (stage/"review.json").write_text(json.dumps(spec,indent=2,ensure_ascii=False),encoding="utf-8")
            stage.rename(dest)
        with db:
            db.execute("INSERT OR IGNORE INTO episodes(id,due,movie,spec) VALUES(?,?,?,?)",
                       (identity,due,digest,json.dumps(spec)))
        print("Watch",dest/"film.mp4")
        print("Review copy, accounts and time in",dest/"review.json")
        print("Episode ID",identity)
        return identity


def approve(db, home, identity):
    row = db.execute("SELECT * FROM episodes WHERE id=?", (identity,)).fetchone()
    if not row:
        raise ValueError("Unknown episode ID.")
    spec = json.loads(row["spec"])
    if fingerprint(spec)!=identity or filehash(home/identity/"film.mp4") != row["movie"]:
        raise ValueError("Review does not match the finished film.")
    if datetime.fromisoformat(row["due"]) <= datetime.now(timezone.utc):
        raise ValueError("Slot has passed. Prepare a new date and review.")
    known = {c["id"]:c for c in channels(spec["organization"])}
    print("Review the entire movie:",home/identity/"film.mp4")
    print(json.dumps(spec,indent=2,ensure_ascii=False))
    for service, target in spec["channels"].items():
        c = known.get(target)
        if not c or c["service"]!=service or c["isQueuePaused"] or (service=="instagram" and c["type"]=="profile"):
            raise ValueError(f"Check the connected {service} account and queue.")
        print(service, c["displayName"], target)
    if not sys.stdin.isatty() or input(f"After watching, type APPROVE {identity[:12]}: ").strip() != "APPROVE "+identity[:12]:
        raise ValueError("Episode remains unapproved.")
    with db:
        db.execute("UPDATE episodes SET approved=1 WHERE id=?",(identity,))
        db.executemany("INSERT OR IGNORE INTO deliveries VALUES(?,?,'ready',NULL)",[(identity,s) for s in SERVICES])


def payload(spec, service, url):
    metadata = {"instagram":{"type":"reel"},
                "youtube":{"title":spec["title"],"categoryId":"1","type":"short","privacy":"public",
                           "madeForKids":spec["made_for_kids"],"isAiGenerated":spec["ai_generated"]},
                "tiktok":{"isAiGenerated":spec["ai_generated"]}}
    return dict(channelId=spec["channels"][service], text=spec["copy"][service], dueAt=spec["due"],
                schedulingType="automatic", mode="customScheduled", needsApproval=False,
                assets=[{"video":{"url":url}}], metadata={service:metadata[service]})


def tick(db, home):
    now = datetime.now(timezone.utc)
    query = """SELECT e.*, d.service,d.state,d.post_id FROM episodes e JOIN deliveries d ON d.episode=e.id
               WHERE e.approved=1 AND d.state IN ('ready','scheduled','sending') ORDER BY due"""
    urls = {}
    errors = []
    for row in db.execute(query).fetchall():
        key = (row["id"],row["service"])
        due = datetime.fromisoformat(row["due"])
        try:
            if row["post_id"]:
                if now < due:
                    continue
                saved = buffer(READ,{"input":{"id":row["post_id"]}})["post"]
                with db:
                    db.execute("UPDATE deliveries SET state=? WHERE episode=? AND service=?",
                               (saved["status"],*key))
                continue
            if due <= now:
                with db:
                    db.execute("UPDATE deliveries SET state='expired' WHERE episode=? AND service=? AND state='ready'",key)
                continue
            if due-now > timedelta(days=3):
                continue
            spec = json.loads(row["spec"])
            if fingerprint(spec)!=row["id"] or spec["movie"]!=row["movie"]:
                raise ValueError("Approval fingerprint mismatch.")
            if row["movie"] not in urls:
                urls[row["movie"]] = media_url(home/key[0]/"film.mp4",row["movie"])
            with db:
                n = db.execute("UPDATE deliveries SET state='verify' WHERE episode=? AND service=? AND state='ready'",key).rowcount
            if not n:
                continue
            result = buffer(CREATE,{"input":payload(spec,key[1],urls[row["movie"]])})["createPost"]
            if result["__typename"]!="PostActionSuccess":
                raise ValueError(result.get("message","Buffer declined the post."))
            post = result["post"]
            with db:
                db.execute("UPDATE deliveries SET state=?,post_id=? WHERE episode=? AND service=?",
                           (post["status"],post["id"],*key))
        except Exception as exc:
            errors.append(f"{key[1]} / {key[0][:12]}: {exc}")
    if errors:
        raise ValueError("\n".join(errors))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--home",type=Path,default=ROOT/"station-data")
    sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("prepare").add_argument("manifest",type=Path)
    sub.add_parser("approve").add_argument("episode_id")
    sub.add_parser("channels")
    sub.add_parser("tick")
    sub.add_parser("status")
    a=p.parse_args()
    home=a.home.resolve()
    with database(home) as db:
        if a.command=="prepare":
            prepare(db,home,a.manifest)
        elif a.command=="approve":
            approve(db,home,a.episode_id)
        elif a.command=="tick":
            tick(db,home)
        elif a.command=="channels":
            for org in buffer("{account {organizations {id name}}}")["account"]["organizations"]:
                print(org,json.dumps(channels(org["id"]),indent=2))
        else:
            for r in db.execute("SELECT id,due,approved,service,state,post_id FROM episodes LEFT JOIN deliveries ON episode=id ORDER BY due"):
                print(*tuple(r))


if __name__=="__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.stderr or str(exc))
    except (ValueError,OSError,KeyError,sqlite3.Error) as exc:
        sys.exit(str(exc))
