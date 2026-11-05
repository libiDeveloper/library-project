$ssms = 'C:\Program Files (x86)\Microsoft SQL Server Management Studio 18\Common7\IDE\Ssms.exe'
New-Item -Path 'HKCU:\Software\Classes\.sql' -Force | Out-Null
Set-ItemProperty -Path 'HKCU:\Software\Classes\.sql' -Name '(Default)' -Value 'sqlfile'
New-Item -Path 'HKCU:\Software\Classes\sqlfile\shell\open\command' -Force | Out-Null
Set-ItemProperty -Path 'HKCU:\Software\Classes\sqlfile\shell\open\command' -Name '(Default)' -Value ('"' + $ssms + '" "%1"')
Remove-Item -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\.sql\OpenWithProgids\ssms.sql.15.0' -Force -ErrorAction SilentlyContinue
Remove-Item -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\.sql\OpenWithList\b' -Force -ErrorAction SilentlyContinue
Write-Host 'Association set:'
cmd /c 'reg query HKCU\\Software\\Classes\\.sql /ve'
cmd /c 'reg query HKCU\\Software\\Classes\\sqlfile\\shell\\open\\command /ve'
