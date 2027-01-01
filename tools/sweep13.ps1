# 1.3 bug sweep (Dan, Dec 31): the first 60 games of the 1.3 test batch, watched for bugs (at least 9 for every Hero).
# Run from the project folder: powershell -ExecutionPolicy Bypass -File tools\sweep13.ps1
python tools/o2_batch.py --seeds 10595-10654 --tag p13 --jobs 12 --env "O2_UNLOCK=Flynn,Crucible,Hildy,Vyx,Perra,Szaro" --env O2_FEATURE=Perra --env O2_FEATURE_SHARE=0.2 --env O2_BUGWATCH=1
python tools/o2_bugcheck.py p13
Compress-Archive -Path out\batch\p13 -DestinationPath out\sweep13.zip -Force
Write-Host "Done. Send Claude this file: out\sweep13.zip"
