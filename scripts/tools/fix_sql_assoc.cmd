@echo off
assoc .sql=sqlfile
ftype sqlfile="C:\Program Files (x86)\Microsoft SQL Server Management Studio 18\Common7\IDE\Ssms.exe" "%1"
assoc .sql
ftype sqlfile
