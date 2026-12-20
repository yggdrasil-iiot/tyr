param(
 [Parameter(Mandatory=$true)][string]$Jar,
 [Parameter(Mandatory=$true)][string]$JarCommit,
 [Parameter(Mandatory=$true)][string]$PreJar,
 [Parameter(Mandatory=$true)][string]$PreJarCommit,
 [string]$Image = "tyr-revision-screen:20261218"
)
# P4-F D4a isolated regression run (docs/P4-F-D4A-REGRESSION.md), on the C5b image (scripts/chain-screen/run.ps1 -Build
# makes it). -Jar is a Bifrost gates jar built with 2.29.0 support, -PreJar one built before it; each commit is recorded
# with the jar's SHA-256. The run itself downloads nothing.
$ErrorActionPreference = "Stop"
$tyrRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "../..")).Path
$jarPath = (Resolve-Path -LiteralPath $Jar).Path; $preJarPath = (Resolve-Path -LiteralPath $PreJar).Path
$stamp = (Get-Date -Format "yyyyMMdd-HHmmss") + "-" + [guid]::NewGuid().ToString("N").Substring(0,8)
$runDir = Join-Path $tyrRoot "build/d4a-isolation/$stamp"
New-Item -ItemType Directory -Path $runDir | Out-Null
$jars = [ordered]@{
 TYR_BIFROST_JAR = [ordered]@{ commit = $JarCommit; sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $jarPath).Hash.ToLower() }
 TYR_BIFROST_JAR_PRE229 = [ordered]@{ commit = $PreJarCommit; sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $preJarPath).Hash.ToLower() }
}
$jarsFile = Join-Path $runDir "jars.json"
[IO.File]::WriteAllText($jarsFile, ($jars | ConvertTo-Json), (New-Object Text.UTF8Encoding $false))
$package = Join-Path $runDir "package.tar"
python -B -c "import pathlib,sys,tarfile; r=pathlib.Path(sys.argv[1]); t=tarfile.open(sys.argv[2],'w'); [t.add(r/n,arcname='tyr/'+n,filter=lambda i: None if '__pycache__' in i.name else i) for n in ['backend','frontend','scripts','contracts','evaluation-contracts','editor-contracts','vendor-contracts','fixtures']]; t.close()" $tyrRoot $package
if ($LASTEXITCODE -ne 0) { throw "Input archive failed" }
$driver = Join-Path $runDir "accept.py"
python -B -c "import pathlib,sys,tarfile; t=tarfile.open(sys.argv[1]); pathlib.Path(sys.argv[2]).write_bytes(t.extractfile('tyr/scripts/d4a-isolation/accept.py').read()); t.close()" $package $driver
if ($LASTEXITCODE -ne 0) { throw "Driver snapshot failed" }
$container = "tyr-d4a-isolation-$stamp"
$createArgs = @("create","--pull=never","--name",$container,"--network","none","--dns","127.0.0.1","--cap-drop","ALL","--security-opt","no-new-privileges","--pids-limit","512","--memory","4g",
 "--mount","type=bind,source=$package,target=/input/package.tar,readonly",
 "--mount","type=bind,source=$driver,target=/input/accept.py,readonly",
 "--mount","type=bind,source=$jarsFile,target=/input/jars.json,readonly",
 "--mount","type=bind,source=$jarPath,target=/input/bifrost-gates.jar,readonly",
 "--mount","type=bind,source=$preJarPath,target=/input/bifrost-pre229.jar,readonly",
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
 Write-Output "D4a isolation evidence: $runDir"
 if ($runExit -ne 0) { throw "Isolated run failed (exit $runExit); see container.log and d4a-isolation-results.json" }
} finally {
 # Only this explicitly named, disposable container is removed. Evidence and image remain.
 docker rm $container | Out-Null
}
