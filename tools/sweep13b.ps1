# Final 1.3 check, part 1 (Dan, Dec 31): the test suite, then the first 60 games watched for bugs. All 36 Heroes.
# Run from the project folder: powershell -ExecutionPolicy Bypass -File tools\sweep13b.ps1
python -m pytest -q tests -n 16 | Tee-Object -FilePath out\suite13b.txt
if ($LASTEXITCODE -ne 0) {
    Write-Host "Some tests failed, so the games did NOT start. Send Claude this file: out\suite13b.txt"
    exit 1
}
Write-Host "Tests passed. Starting the first 60 games."
python tools/o2_batch.py --seeds 11706-11765 --tag p13b --jobs 12 --env "O2_UNLOCK=Flynn,Crucible,Hildy,Vyx,Perra,Szaro" --env O2_FEATURE=Jiao --env O2_FEATURE_SHARE=0.2 --env O2_BUGWATCH=1
python tools/o2_bugcheck.py p13b
Compress-Archive -Path out\batch\p13b -DestinationPath out\sweep13b.zip -Force
Write-Host "Done. Send Claude this file: out\sweep13b.zip"
