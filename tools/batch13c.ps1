# 1.3 after the Jan 1 changes, part 2: the other 540 games, after Claude says the first 60 are clean.
# Run from the project folder: powershell -ExecutionPolicy Bypass -File tools\batch13c.ps1
python tools/o2_batch.py --seeds 12766-13305 --tag p13c --jobs 12 --env "O2_UNLOCK=Flynn,Crucible,Hildy,Vyx,Perra,Szaro" --env "O2_FEATURE=Yago,Flynn,Syrelle,Qadir,Mara,Vyx" --env O2_FEATURE_SHARE=0.4 --env O2_BUGWATCH=1
python tools/o2_bugcheck.py p13c
Compress-Archive -Path out\batch\p13c -DestinationPath out\p13c.zip -Force
Write-Host "Done. Send Claude this file: out\p13c.zip"
