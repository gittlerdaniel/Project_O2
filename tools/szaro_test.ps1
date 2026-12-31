# Szaro's launch check (Dan, Dec 31): 10 games with him as the ADC (the same 10 again after his 1.3 changes), recording how he uses each move.
# Run from the project folder: powershell -ExecutionPolicy Bypass -File tools\szaro_test.ps1
python tools/o2_batch.py --seeds 10585-10594 --tag szaro_adc2 --jobs 10 --env O2_UNLOCK=Szaro --env O2_FEATURE=Szaro --env O2_FEATURE_SHARE=1 --env O2_WATCH=Szaro
Compress-Archive -Path out\batch\szaro_adc2 -DestinationPath out\szaro_test2.zip -Force
Write-Host "Done. Send Claude this file: out\szaro_test2.zip"
