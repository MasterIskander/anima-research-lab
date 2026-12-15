$ErrorActionPreference = 'Stop'

$root = if ($PSScriptRoot) { $PSScriptRoot } else { (Get-Location).Path }
$utf8 = New-Object System.Text.UTF8Encoding($false)

# --- 1. PostgreSQL только на loopback ---
$composePath = Join-Path $root 'docker-compose.yml'
if (-not (Test-Path -LiteralPath $composePath)) {
    throw "Не найден файл: $composePath"
}

$compose = Get-Content -LiteralPath $composePath -Raw -Encoding UTF8
if ([string]::IsNullOrWhiteSpace($compose)) {
    throw "Файл пуст, прерываю: $composePath"
}

$old = '"5432:5432"'
$new = '"127.0.0.1:5432:5432"'

if ($compose.Contains($new)) {
    Write-Host 'ports: уже ограничено 127.0.0.1 — пропуск'
}
elseif ($compose.Contains($old)) {
    $compose = $compose.Replace($old, $new)
    if (-not $compose.EndsWith("`n")) { $compose += "`n" }
    [System.IO.File]::WriteAllText($composePath, $compose, $utf8)
    Write-Host 'ports: "5432:5432" -> "127.0.0.1:5432:5432"'
}
else {
    throw 'Не нашёл строку "5432:5432" — файл не изменён, правь вручную'
}

# --- 2. .gitattributes ---
$attributes = @'
* text=auto eol=lf
*.ps1 text eol=crlf
*.bat text eol=crlf
*.cmd text eol=crlf
*.sh  text eol=lf
'@
$attributes += "`n"

$attrPath = Join-Path $root '.gitattributes'
[System.IO.File]::WriteAllText($attrPath, $attributes, $utf8)
Write-Host 'created  .gitattributes'

# --- проверка ---
Write-Host ''
Select-String -LiteralPath $composePath -Pattern '5432' | ForEach-Object { Write-Host $_.Line.Trim() }
Write-Host 'DONE'