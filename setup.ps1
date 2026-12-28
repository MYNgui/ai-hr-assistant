$ErrorActionPreference = "Stop"
$path = Join-Path $PSScriptRoot ".env"
if (!(Test-Path $path)) {
    Copy-Item (Join-Path $PSScriptRoot ".env.example") $path
}
foreach ($name in "POSTGRES_PASSWORD", "JWT_SECRET") {
    $content = [IO.File]::ReadAllText($path)
    if ($content -match "(?m)^$name=[^\r\n]+") { continue }
    $secret = python -c "import secrets; print(secrets.token_hex(32))"
    if (!$secret) { throw "Python is required for local setup." }
    if ($content -match "(?m)^$name=") {
        $content = $content -replace "(?m)^$name=", "$name=$secret"
    } else {
        $content += "`n$name=$secret`n"
    }
    [IO.File]::WriteAllText($path, $content)
}
$demo = Join-Path $PSScriptRoot ".env.demo"
if (!(Test-Path $demo)) {
    $lines = foreach ($role in "ADMIN", "HR", "EMPLOYEE") {
        $password = python -c "import secrets; print(secrets.token_urlsafe(18))"
        if (!$password) { throw "Cannot generate demo passwords." }
        "DEMO_${role}_PASSWORD=$password"
    }
    $lines | Set-Content -Encoding ascii $demo
}
