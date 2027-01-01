# 1.3 after the Jan 1 changes, part 1: the test suite, then the first 60 games watched for bugs.
# Run from the project folder: powershell -ExecutionPolicy Bypass -File tools\sweep13c.ps1
python -m pytest -q tests -n 16 | Tee-Object -FilePath out\suite13c.txt
if ($LASTEXITCODE -ne 0) {
    Write-Host "Some tests failed, so the games did NOT start. Send Claude this file: out\suite13c.txt"
    exit 1
}
Write-Host "Tests passed. Starting the first 60 games."
python tools/o2_batch.py --seeds 12706-12765 --tag p13c --jobs 12 --env "O2_UNLOCK=Flynn,Crucible,Hildy,Vyx,Perra,Szaro" --env "O2_FEATURE=Yago,Flynn,Syrelle,Qadir,Mara,Vyx" --env O2_FEATURE_SHARE=0.4 --env O2_BUGWATCH=1
python tools/o2_bugcheck.py p13c
Compress-Archive -Path out\batch\p13c -DestinationPath out\sweep13c.zip -Force
Write-Host "Done. Send Claude this file: out\sweep13c.zip"
