# Sanjeev Kapoor Daily Data Pipeline

This pipeline scrapes recipe data from `https://www.sanjeevkapoor.com/veg?page=...` and extracts exactly 7 columns:

1. `recipe_name`
2. `ingredients`
3. `methods`
4. `cuisines`
5. `prep_time`
6. `cook_time`
7. `others`

It also avoids duplicates by storing already-scraped recipe URLs in `data/state.json`.

## Files

- `src/scrape_sanjeev.js` -> main scraper
- `register_daily_task.ps1` -> creates daily 10:00 AM scheduler task
- `scripts/scrape_sanjeev.py` -> Python scraper version
- `register_python_daily_task.ps1` -> creates daily 10:00 AM Python scheduler task
- `data/state.json` -> dedup state + all scraped records
- `data/recipes.csv` -> output CSV (7 columns)
- `data/daily/new_YYYY-MM-DD.csv` -> only newly added rows from that run (India date)

## Run Once (manual)

```powershell
cd "C:\Users\Balaji Jadhav\OneDrive\Documents\New project\sanjeevkapoor_pipeline"
node .\src\scrape_sanjeev.js --start-page 1 --max-pages 20 --delay-ms 900
```

## Daily Schedule at 10:00 AM (IST)

```powershell
cd "C:\Users\Balaji Jadhav\OneDrive\Documents\New project\sanjeevkapoor_pipeline"
powershell -ExecutionPolicy Bypass -File .\register_daily_task.ps1 -RunTime "10:00" -StartPage 1 -MaxPages 20
```

## Python Version (Manual + Scheduler)

Install dependencies:

```powershell
py -m pip install requests beautifulsoup4
```

Run once:

```powershell
cd "C:\Users\Balaji Jadhav\OneDrive\Documents\New project\sanjeevkapoor_pipeline"
py .\scripts\scrape_sanjeev.py --start-page 1 --max-pages 20 --delay-sec 0.9
```

Create daily 10:00 AM task:

```powershell
cd "C:\Users\Balaji Jadhav\OneDrive\Documents\New project\sanjeevkapoor_pipeline"
powershell -ExecutionPolicy Bypass -File .\register_python_daily_task.ps1 -RunTime "10:00" -PythonExe "py" -StartPage 1 -MaxPages 20 -DelaySec 0.9
```

Important:
- Windows Task Scheduler uses your **system timezone**.
- To run at 10:00 AM India time, keep system timezone as **India Standard Time**.

## How duplicate prevention works

- Every recipe URL is stored in `data/state.json` under `seen_urls`.
- On the next run, already-seen URLs are skipped.
- Only new recipes are added.

## Output format

`data/recipes.csv` is regenerated from saved records every run and contains only the 7 requested columns.

`data/daily/new_YYYY-MM-DD.csv` is created when new recipes are found and contains only that run's new rows (same 7 columns). Date is based on IST (`Asia/Kolkata`).
