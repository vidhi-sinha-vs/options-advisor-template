# Claude Code setup (one-time)

The short version is in the repo's `README.md`: run `bash init.sh` in a
terminal, then open the folder in Claude Code and type `/setup`. This page is
the detail behind each step and the optional extras.

## 1. What you need

- macOS or Linux, Python 3.9 or newer, git.
- Claude Code — the desktop app's Code tab or the `claude` CLI — signed in on a
  Claude plan. No Anthropic API key is needed.
- Optional: a Polygon.io (Massive) market-data key (section 3), and Chrome with
  the Claude extension if you want the advisor to read pages you are signed in
  to, such as your broker's history or an IV-percentile page.

## 2. What `init.sh` does

| Step | What happens | If you skip it |
|---|---|---|
| Python environment | creates `.venv`, installs `pytest` (the engine uses only the standard library) | tests cannot run |
| Market-data key | asks for it with hidden input and writes `.env` (gitignored) | prices and IV are asked of you |
| Privacy check | installs the `pre-commit` and commit-message hooks (`privacy-scan.sh --install`) | nothing stops a figure reaching a commit |
| Starter facts | `starter/seed.py` loads the defaults into `memory/` as `inferred` | the advisor has no rules to read |
| Checks | runs the test suite and `cowork-check.sh` (an environment check; the name is historical) | — |

Then, inside Claude Code, in this folder:

```
/plugin marketplace add <absolute path of this folder>
/plugin install options-advisor@options-advisor-local
/setup
```

## 3. Market data

One service is called by the code: Polygon.io (now branded Massive), from
`scripts/marketdata.py`. It supplies daily price bars, the options chain
snapshot (implied volatility, delta, open interest), treasury yields, news and
market hours. See `MARKETDATA.md` for what each field is used for.

- **As built, the scan needs two plans:** *Options Starter* (the free options
  tier returns no greeks or IV) and *Stocks Starter* (the free stocks tier is
  end-of-day only and limited to a few calls a minute, and the scan has no
  throttling). Both are delayed about fifteen minutes; neither returns bid/ask.
  Check current prices and terms on the provider's own pricing page.
- **Free route:** no key at all. The advisor asks for spot, IV, delta and the
  credit, which your broker shows. The pre-market scan and the automatic
  regime reads are off.
- Other providers (a broker's own API, other data APIs) would each need a new
  adapter written and tested against `marketdata.py`; none is a drop-in.

Use your own key — data plans are licensed per person.

| Area | Default | Optional |
|---|---|---|
| Sync | local commits only | your own private remote (section 5) |
| Backup of private data | none | `backup.sh` to another disk (section 6) |
| Scheduled work | none | the pre-market job on weekdays (section 7) |
| Deep research | off until Dynamic workflows is on (section 4) | — |

## 4. Dynamic workflows (deep research)

The research harness (`.claude/workflows/deep-research.js`, invoked per
`skills/directing-research/SKILL.md`) needs the **Dynamic workflows** feature:
Claude Code 2.1.154 or newer and `"enableWorkflows": true` visible to the
runtime. A deep run starts roughly fifty to a hundred agents and uses a large
amount of your plan's allowance; the advisor asks which tier before starting.

**Known trap:** the desktop app's Settings → Dynamic workflows toggle can show
ON without saving the setting. If the research skill does not appear in a
session, add this to `~/.claude/settings.json` (your user settings, not the
repo's `.claude/`):

```json
{ "enableWorkflows": true }
```

## 5. Sync and a private remote (optional)

Two hooks in `.claude/settings.json` run automatically:

- **Session start** — `check-remote.sh`, read-only: reports if a remote is
  ahead or unreachable, or if an earlier checkpoint did not go through.
- **End of each turn** — `check-checkpoint.sh` commits the routine files (usage
  log, memory index, BACKLOG lines, dated research files) on `main` and pushes
  only its own commits.

With no `origin` remote, nothing is pushed and nothing needs configuring.

To keep an off-machine copy, create a repository of your own and make it
**private**:

```bash
gh auth login
gh repo create <your-name>/options-advisor --private --source=. --remote=origin --push
```

Never paste a token into the remote URL or into any file in this repo. **Do not
use a fork of a public repository** — it is public, and your memory index and
usage log would be published to it. To pause syncing, create an empty file
`store/.no-sync`; delete it to resume.

If you use the system from two machines, `store/` and `memory/` do not travel
with git (by design). Move them yourself as an encrypted archive and keep them
in exactly one place, or the two copies silently diverge.

## 6. Backing up private data

`store/` and `memory/` are gitignored and exist on this disk only.

1. Create the passphrase in your Keychain. It prompts you; the advisor never
   sees or types it:
   ```bash
   security add-generic-password -a "$USER" -s options-advisor-backup -w
   ```
2. Tell it where to write — a folder on another disk, never inside the repo:
   ```bash
   echo "/Volumes/<your-disk>/options-advisor-backups" > store/.backup-dest
   ```
3. Run it, then prove the archive restores (it prints the exact `--verify`
   command for the archive it wrote):
   ```bash
   bash skills/options-advisor/scripts/backup.sh
   ```

The end-of-turn hook prints one line when a backup has never run or is older
than seven days. If the passphrase is lost the archives cannot be opened —
keep it in a password manager as well.

## 7. Pre-market job (optional)

`scripts/premarket.py` runs the daily scan, writes the readout to
`store/dashboard/morning.md`, and raises one desktop notification when
something is new: a loss line fired, a written level first fired in the last
two sessions, a plan due today, or a scan that failed. It is plain code — no
model runs, nothing is advised or decided, nothing leaves `store/`. It needs
the market-data key.

Try it once by hand (two to three minutes; `--no-notify` skips the pop-up):

```bash
.venv/bin/python skills/options-advisor/scripts/premarket.py --no-notify
```

To run it every weekday, create a scheduled task in the Claude desktop app
whose only instruction is to run that one command, half an hour before the
open in your time zone. The task runs only while the app is open, and its
first run may pause to ask permission — approve it once on the task's page. A
`launchd` agent also works, but macOS limits background access to the Desktop
folder, so keep the repo elsewhere or grant the Python binary access. A
skipped morning is harmless: the scan then runs with your first question.

## 8. Keeping the engine current

If the person you got this from publishes improvements, pull them into your
copy as a second remote (`git remote add upstream <url>`, then merge from it in
a building session with the tests run before and after). Your `store/`,
`memory/*.md` and `.env` are never touched by a pull. `memory/INDEX.md`,
`usage/events.jsonl` and `BACKLOG.md` are yours and will differ from upstream;
keep your side on a conflict.
