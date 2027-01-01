# The 1.3 test batch (Dan, Dec 31): the other 940 games after the 60 of the bug sweep (sweep13.ps1), all 36 Heroes. Checks the code first.
# Run from the project folder: powershell -ExecutionPolicy Bypass -File tools\batch13.ps1
python -m pytest -q tests -n 16 | Tee-Object -FilePath out\suite13.txt
if ($LASTEXITCODE -ne 0) {
    Write-Host "Some tests failed, so the batch did NOT start. Send Claude this file: out\suite13.txt"
    exit 1
}
Write-Host "Tests passed. Starting the other 940 games."
python tools/o2_batch.py --seeds 10655-11594 --tag p13 --jobs 12 --env "O2_UNLOCK=Flynn,Crucible,Hildy,Vyx,Perra,Szaro" --env O2_FEATURE=Perra --env O2_FEATURE_SHARE=0.2 --env O2_BUGWATCH=1
python tools/o2_bugcheck.py p13
Compress-Archive -Path out\batch\p13 -DestinationPath out\p13.zip -Force
Write-Host "Done. Send Claude this file: out\p13.zip"
