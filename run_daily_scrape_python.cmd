@echo off
cd /d "C:\Project_VIII\recipe_data_extractor_pipeline"
.\.python311\python.exe "C:\Project_VIII\recipe_data_extractor_pipeline\scripts\scrape_sanjeev.py" --start-page 1 --max-pages 20 --delay-sec 0.9
