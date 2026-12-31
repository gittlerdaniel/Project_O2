# Perra AD v SD (Dan, Dec 31): 10 games each as a Jungler and as a Tank; the AD and SD runs play the same lineups.
# Run from the project folder: powershell -ExecutionPolicy Bypass -File tools\perra_test.ps1
$common = @("--env", "O2_UNLOCK=Perra", "--env", "O2_FEATURE=Perra", "--env", "O2_FEATURE_SHARE=1")
$tags = @()
foreach ($pos in "Jungle", "Tank") {
    foreach ($style in "AD", "SD") {
        $tag = "perra_$($pos.ToLower())_$($style.ToLower())"
        $tags += "out\batch\$tag"
        python tools/o2_batch.py --seeds 10575-10584 --tag $tag --jobs 10 @common --env "O2_FEATURE_POS=$pos" --env "O2_STYLE=$style"
    }
}
Compress-Archive -Path $tags -DestinationPath out\perra_test.zip -Force
Write-Host "Done. Send Claude this file: out\perra_test.zip"
