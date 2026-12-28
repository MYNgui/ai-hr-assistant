$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
    docker compose exec -T backend python -m app.seed
    if ($LASTEXITCODE) { throw "Employee seed failed." }
    Get-Content .env.demo | docker compose exec -T backend python -m app.seed_users
    if ($LASTEXITCODE) { throw "User seed failed." }
} finally {
    Pop-Location
}

