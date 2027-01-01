# Final 1.3 check, part 2 (Dan, Dec 31): the other 940 games, after Claude says the first 60 are clean.
# Run from the project folder: powershell -ExecutionPolicy Bypass -File tools\batch13b.ps1
python tools/o2_batch.py --seeds 11766-12705 --tag p13b --jobs 12 --env "O2_UNLOCK=Flynn,Crucible,Hildy,Vyx,Perra,Szaro" --env O2_FEATURE=Jiao --env O2_FEATURE_SHARE=0.2 --env O2_BUGWATCH=1
python tools/o2_bugcheck.py p13b
Compress-Archive -Path out\batch\p13b -DestinationPath out\p13b.zip -Force
Write-Host "Done. Send Claude this file: out\p13b.zip"
