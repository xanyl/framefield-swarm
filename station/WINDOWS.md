# Windows episode publishing station

One chosen episode goes to Instagram Professional, YouTube Shorts, and TikTok at **09:00 or 18:00 America/New_York**, including daylight-saving changes. Assign a separate episode to each slot. An empty slot stays empty. A human approves the exact render, post text, three account IDs, audience choice and release time. The creative agent can prepare episodes. The owner runs the interactive approval command.

## Set up the Dell

1. Extract the entire archive to a persistent folder on the Dell. Install Python 3.9 or newer and FFmpeg 5.1+ with ffprobe, libx264 and AAC on PATH.
2. Double-click **Setup-Windows.cmd** to install the dependencies and project skill. Alternatively, from PowerShell in the extracted folder, run these commands. The last command benchmarks the sample on your hardware.

~~~powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r station\requirements.txt
.\.venv\Scripts\python.exe install.py --project .
.\.venv\Scripts\python.exe dell_benchmark.py --out baseline
~~~

3. In Buffer, connect the three intended accounts, grant posting access and enable automatic publishing for each. Select the professional Instagram profile. Create a Buffer API key. Configure a private Cloudflare R2 bucket for staging, with a bucket-scoped read/write token. The worker uploads approved media with a content-hash key and gives Buffer a seven-day signed HTTPS URL. Set a bucket lifecycle rule for the episodes/ prefix, for example 14 days. Keep the bucket private. Check your account's storage and operation allowances. [Buffer pricing](https://buffer.com/pricing) · [Buffer media](https://developers.buffer.com/guides/hosting-media.html) · [R2 signed URLs](https://developers.cloudflare.com/r2/api/s3/presigned-urls/)
4. In Windows **Edit environment variables for your account**, add BUFFER_API_KEY, R2_ACCOUNT_ID, R2_BUCKET, R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY. Keep secrets on the Dell and out of episode files. Open a fresh terminal. Run the read-only channel lookup and record the IDs in your local manifest.

~~~powershell
.\.venv\Scripts\python.exe station\publisher.py channels
~~~

## Select and approve each episode

Ask the installed /swarm skill to make the selected episode and save its project.json, clean script and SRT. For this station the project must reference the captions and finished audio. Set the exact spoken words in the script file. Use the sample assets for a first local trial. Copy station/episode.example.json to station/episode.json, choose a future calendar date and either 09:00 or 18:00, enter the three IDs and per-platform post copy, and confirm this episode's audience and AI disclosure choices. Project and script paths are relative to the episode JSON.

~~~powershell
.\.venv\Scripts\python.exe station\publisher.py prepare station\episode.json
~~~

Preparation runs locally without credentials. It renders with two workers, decodes the complete video and audio, verifies 9:16 H.264/AAC, checks the script against the subtitles, checks duration and rejects near-silent soundtracks. Watch the finished film for speech quality, facts, rights, caption placement and visual continuity. Open review.json to see each account, text and time. If you want changes, edit the source and prepare it again. Approval is attached to one fingerprint. To approve, substitute the printed episode ID below and type the confirmation at the prompt yourself.

~~~powershell
.\.venv\Scripts\python.exe station\publisher.py approve EPISODE_ID
.\.venv\Scripts\python.exe station\publisher.py tick
.\.venv\Scripts\python.exe station\publisher.py status
~~~

The tick queues approved episodes up to three days ahead. It skips elapsed slots and checks Buffer's reported status after a scheduled time. Once Buffer accepts all three posts the Dell can sleep through publication. The selected copy and current platform rules still apply. Keep station-data on local persistent storage and back it up with the SQLite database. The database tracks each account independently.

## Enable recurring runs

From PowerShell on the Dell, run **.\station\register.ps1**. This installs a Windows Task Scheduler job under your Windows account that checks the queue every 30 minutes while you are logged in. It handles missed checks after wake and uses Eastern time regardless of the PC's local zone. Open Task Scheduler to check Last Run Result. If you need operation after an unattended reboot, choose **Run whether user is logged on or not** in the task properties with your own Windows account. No Codex subscription is needed for the scheduled worker. To disable the worker, use Task Scheduler; posts already accepted by Buffer are managed in Buffer.

Each account moves independently from ready to scheduled to sent or error. A verify entry means the request outcome needs checking, including a lost network response. The station holds that entry to prevent duplicate uploads. Check that specific account and slot in Buffer. If accepted, track the existing post in Buffer; if absent, schedule that one missing delivery manually from the already-approved media. For a platform rejection or expired slot, correct it in Buffer. A scheduled receipt confirms acceptance, and sent is Buffer's delivery report. Never reset the database to retry a job.
