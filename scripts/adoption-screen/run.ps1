param(
 [Parameter(Mandatory=$true)][string]$Jar,
 [Parameter(Mandatory=$true)][string]$JarCommit,
 [string]$Image = "tyr-revision-screen:20261218",
 [string]$Base = "tyr-a14:20261218",
 [switch]$Build
)
# P4-F D4b isolated browser acceptance of the direct screen path (docs/P4-F-D4B-ADOPTION-SCREEN.md), on the B4b image
# (scripts/revision-screen; -Build makes it as scripts/chain-screen/run.ps1 does). -Jar is a Bifrost gates jar with 2.29.0
# support; its commit and SHA-256 are recorded and checked. The acceptance run itself downloads nothing.
$ErrorActionPreference = "Stop"
$tyrRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "../..")).Path
if ($Build) {
 $context = Join-Path ([IO.Path]::GetTempPath()) ("tyr-chain-screen-" + [guid]::NewGuid().ToString("N") + ".tar")
 python -B -c "import sys,tarfile; t=tarfile.open(sys.argv[1],'w',format=tarfile.USTAR_FORMAT); t.add(sys.argv[2],arcname='Dockerfile'); t.add(sys.argv[3],arcname='requirements-contracts.txt'); t.close()" $context (Join-Path $PSScriptRoot "../revision-screen/Dockerfile") (Join-Path $tyrRoot "requirements-contracts.txt")
 if ($LASTEXITCODE -ne 0) { throw "Build context failed" }
 $ErrorActionPreference = "Continue"
 cmd /c "docker build --build-arg BASE=$Base -t $Image - < `"$context`" 2>&1"
 $buildExit = $LASTEXITCODE; $ErrorActionPreference = "Stop"; Remove-Item -LiteralPath $context
 if ($buildExit -ne 0) { throw "Image build failed" }
}
$jarPath = (Resolve-Path -LiteralPath $Jar).Path
$stamp = (Get-Date -Format "yyyyMMdd-HHmmss") + "-" + [guid]::NewGuid().ToString("N").Substring(0,8)
$runDir = Join-Path $tyrRoot "build/adoption-screen/$stamp"
New-Item -ItemType Directory -Path $runDir | Out-Null
$jarFile = Join-Path $runDir "jar.json"
[IO.File]::WriteAllText($jarFile, ([ordered]@{ commit = $JarCommit; sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $jarPath).Hash.ToLower() } | ConvertTo-Json), (New-Object Text.UTF8Encoding $false))
$package = Join-Path $runDir "package.tar"
python -B -c "import pathlib,sys,tarfile; r=pathlib.Path(sys.argv[1]); t=tarfile.open(sys.argv[2],'w'); [t.add(r/n,arcname='tyr/'+n,filter=lambda i: None if '__pycache__' in i.name else i) for n in ['backend','frontend','scripts','contracts','evaluation-contracts','editor-contracts','vendor-contracts','fixtures']]; t.close()" $tyrRoot $package
if ($LASTEXITCODE -ne 0) { throw "Input archive failed" }
$driver = Join-Path $runDir "accept.py"
python -B -c "import pathlib,sys,tarfile; t=tarfile.open(sys.argv[1]); pathlib.Path(sys.argv[2]).write_bytes(t.extractfile('tyr/scripts/adoption-screen/accept.py').read()); t.close()" $package $driver
if ($LASTEXITCODE -ne 0) { throw "Driver snapshot failed" }
$container = "tyr-adoption-screen-$stamp"
$createArgs = @("create","--pull=never","--name",$container,"--network","none","--dns","127.0.0.1","--cap-drop","ALL","--security-opt","no-new-privileges","--pids-limit","512","--memory","3g","--shm-size","256m",
 "--mount","type=bind,source=$package,target=/input/package.tar,readonly",
 "--mount","type=bind,source=$driver,target=/input/accept.py,readonly",
 "--mount","type=bind,source=$jarFile,target=/input/jar.json,readonly",
 "--mount","type=bind,source=$jarPath,target=/input/bifrost-gates.jar,readonly",
 "--mount","type=bind,source=$runDir,target=/evidence",$Image,"python","-B","/input/accept.py")
$createArgs | ConvertTo-Json | Out-File -LiteralPath (Join-Path $runDir "docker-arguments.json") -Encoding utf8
docker @createArgs | Out-File -LiteralPath (Join-Path $runDir "container-id.txt") -Encoding utf8
if ($LASTEXITCODE -ne 0) { throw "Container creation failed" }
try {
 docker image inspect $Image | Out-File -LiteralPath (Join-Path $runDir "image-inspect.json") -Encoding utf8
 $ErrorActionPreference = "Continue"
 docker start --attach $container 2>&1 | Out-File -LiteralPath (Join-Path $runDir "container.log") -Encoding utf8
 $runExit = $LASTEXITCODE
 $ErrorActionPreference = "Stop"
 docker inspect $container | Out-File -LiteralPath (Join-Path $runDir "docker-inspect-after.json") -Encoding utf8
 Write-Output "Adoption screen evidence: $runDir"
 if ($runExit -ne 0) { throw "Acceptance failed (exit $runExit); see container.log and adoption-screen-results.json" }
} finally {
 # Only this explicitly named, disposable container is removed. Evidence and image remain.
 docker rm $container | Out-Null
}
