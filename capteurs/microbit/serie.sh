#!/bin/bash
# Affiche en direct la liaison serie du micro:bit. Ctrl+C pour quitter.
# Usage : serie.sh [port]   (COM4 par defaut)
exec powershell.exe -NoProfile -Command "
\$p = New-Object System.IO.Ports.SerialPort '${1:-COM4}',115200
\$p.DtrEnable = \$true
try { \$p.Open(); while (\$true) { \$l = \$p.ReadLine().Trim(); [Console]::WriteLine((Get-Date -Format 'HH:mm:ss') + '  ' + \$l) } }
finally { \$p.Close() }"
