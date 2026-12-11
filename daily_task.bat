@echo off
rem tw_backtest daily pipeline - slots 15:10/17:10/19:10/21:10/23:10 weekdays
rem 1) official TWSE/TPEX daily append (fast, available ~14:00)
rem 2) if prices fresh and today's scan not done yet -> full run_daily once
rem ASCII only - Chinese in .bat breaks on cp950
cd /d G:\Stock\tw_backtest\tw_backtest
if not exist logs mkdir logs
rem utf-8 stdout: emoji in notify/log crashed under cp950 (2026-11-06..08 nightly)
set PYTHONIOENCODING=utf-8
rem AVG TLS interception (2026-11-12 machine-wide): merge Windows cert store
rem into certifi so every requests-based step below keeps verification ON
G:\python\python.exe ssl_trust.py >> logs\daily_task.log 2>&1
set SSL_CERT_FILE=G:\Stock\tw_backtest\tw_backtest\_ca_bundle.pem
set REQUESTS_CA_BUNDLE=G:\Stock\tw_backtest\tw_backtest\_ca_bundle.pem
G:\python\python.exe fetch_daily_official.py >> logs\daily_task.log 2>&1
G:\python\python.exe check_run_needed.py >> logs\daily_task.log 2>&1
if errorlevel 1 (
  G:\python\python.exe run_daily.py >> logs\daily_task.log 2>&1
)
rem self-guard: rescan attention board if it is older than latest prices
rem (2026-11-06 crash day: TWSE files lagged, board stuck on 11-05 all night)
G:\python\python.exe refresh_attention.py >> logs\daily_task.log 2>&1
rem disposal radar: exchange disposal + attention notices (4 requests) and
rem branch top15 for new names only (cached); page /disposal radar reads the json
G:\python\python.exe -X utf8 disposal_watch.py refresh >> logs\daily_task.log 2>&1
rem margin/short data publishes ~21:00, institutional ~16:00 - keep chips fresh
rem in every evening slot even after run_daily already completed (gap-aware, cheap)
G:\python\python.exe fetch_institutional.py --mode update >> logs\daily_task.log 2>&1
rem taifex tick->1min K archive (free window is only last 30 sessions - hoard daily)
G:\python\python.exe fetch_taifex_ticks.py >> logs\daily_task.log 2>&1
G:\python\python.exe fetch_margin.py --mode update >> logs\daily_task.log 2>&1
rem TWSE official monthly market P/E (published 7th business day) + nowcast
rem cache for the P/E river chart - self-guarded, no request when up to date
G:\python\python.exe fetch_twse_pe.py >> logs\daily_task.log 2>&1
rem chip inventory-cycle lights (customers of TSMC): monthly revenue + quarterly
rem inventory cache for the macro page - file-cached, few requests when fresh
G:\python\python.exe chip_cycle.py fetch >> logs\daily_task.log 2>&1
rem daily money-flow journal article - self-guarded: needs today's institutional
rem data (16:00+), local Claude engine, and skips if already generated today
G:\python\python.exe money_flow_daily.py >> logs\daily_task.log 2>&1
rem daily index structure map (two-ruler fib + decision tree) - self-guarded
G:\python\python.exe index_map.py >> logs\daily_task.log 2>&1
rem data freshness watchdog: each feed has a due time; past due and still
rem stale -> re-run its fetcher -> alert only if still broken (2026-11-12,
rem fourth same-shape incident: margin stuck on 11-11 all evening)
G:\python\python.exe data_doctor.py >> logs\daily_task.log 2>&1
rem LINE notifications DECOUPLED from run_daily (2026-10-28: pipeline died
rem mid-run two days in a row and notifications at the tail never executed).
rem runs every slot; each step is idempotent via once-per-day markers.
G:\python\python.exe notify_push.py >> logs\daily_task.log 2>&1
rem financial fingerprint card on the one-stock page: FinMind balance sheet +
rem cash flow and MOPS expense split, only for stocks whose latest quarter is
rem not cached yet (max 80 per slot, stops on rate limit). placed after
rem notify_push so a slow fill never delays notifications.
G:\python\python.exe -X utf8 fin_print.py fill 80 >> logs\daily_task.log 2>&1
rem rate path (market-implied fed path, replaces the dot plot on the macro page):
rem FRED public csv via curl. self-guarded - no request when files are under
rem 7h old (so twice a day). after notify_push so a slow FRED never delays it.
G:\python\python.exe -X utf8 rate_path.py fetch >> logs\daily_task.log 2>&1
rem sync locally-generated Claude artifacts (sentiment/confidence) to git so
rem the cloud app can display them without any API key
rem directory-level add: gitignore keeps only sentiment_*/confidence_* csv;
rem glob pathspec would go fatal when no file exists yet and abort the whole add
rem add ALL data dirs: leftover unstaged files once jammed pull --rebase for 4 days (2026-10-27)
git add -A data scan_results >> logs\daily_task.log 2>&1
git commit -m "data: daily sentiment/confidence sync" >> logs\daily_task.log 2>&1
rem --autostash: uncommitted code edits used to stop this pull, so every push was
rem rejected and the cloud stayed stale for a week (2026-11-17..24). stash, pull, restore.
git pull --rebase --autostash origin main >> logs\daily_task.log 2>&1
rem a conflicting rebase would stay half-done with the edits still stashed:
rem abort it (restores branch + edits); push below is then rejected and logged
if exist .git\rebase-merge git rebase --abort >> logs\daily_task.log 2>&1
if exist .git\rebase-apply git rebase --abort >> logs\daily_task.log 2>&1
git push origin main >> logs\daily_task.log 2>&1
exit /b 0
