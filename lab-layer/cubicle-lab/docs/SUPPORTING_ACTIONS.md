# Supporting Actions (manual, safe)

Two GitHub Actions added Dec 1, 2026. Both are **workflow_dispatch only**: no schedule,
no automatic trigger, no live model calls, no submissions, no publishing.

## jobs-feed (`.github/workflows/jobs-feed.yml`)

Fetches free public job feeds (RemoteOK, Remotive, Arbeitnow, WeWorkRemotely),
normalizes **metadata only** (title, company, URL, location, date, source), dedups by
canonical URL, flags stale postings (default >30 days), and can HEAD-check a bounded
number of links for closed postings. Writes `public/jobs.json` + uploads a report artifact.

- Filters live in `ci/jobs_feeds.json` as editable data:
  - `include_keywords`: cybersecurity focus (GRC, offensive, audit, compliance, SOC terms).
  - `exclude_keywords`: trainer/instructor roles (per the user's recorded decision,
    except German Ausbildung), sales/marketing.
  - `rank_down_keywords`: SOC roles are kept but ranked below offensive/GRC
    (user has no SOC experience; preference, not a ban).
  - `location_priorities`: Gulf → Germany → English-speaking abroad → remote → Egypt.
- Never stores CVs, personal emails, application logs, or secrets.
- Run it manually: Actions → jobs-feed → Run workflow. A schedule requires the
  user's explicit approval first.

## publish-preflight (`.github/workflows/publish-preflight.yml`)

Pre-publish checks for a draft video. **Report only** — never uploads or publishes.
Checks: duration range, resolution floor, audio stream + mean volume (ffprobe/ffmpeg),
cover image dimensions, title lint (length, ALL CAPS, hashtag/emoji load, banned words).
Thresholds are dispatch inputs. Warn-only: exit 0 with warnings; exit 1 only on hard
errors (unreadable file).

- `self_test=true` generates a synthetic test video in the runner (no repo media needed).
- Private or unpublished media must NOT be committed to this public repo; point the
  workflow only at sanitized fixtures.

## Tests

`ci/test_jobs_feed.py` (offline fixtures) and `ci/test_video_preflight.py` (synthetic
ffmpeg fixtures) run locally and inside the jobs-feed workflow.
