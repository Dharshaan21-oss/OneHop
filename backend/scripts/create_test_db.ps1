# Creates the separate onehop_test database (inside your existing onehop-postgres container) and loads the schema.
# Your real onehop_db is never touched. Run from the backend folder:  .\scripts\create_test_db.ps1
$ErrorActionPreference = "Stop"
docker exec -i onehop-postgres psql -U onehop_user -d postgres -c "CREATE DATABASE onehop_test;"
Get-Content ..\database\onehop_schema.sql -Raw | docker exec -i onehop-postgres psql -U onehop_user -d onehop_test
docker exec -i onehop-postgres psql -U onehop_user -d onehop_test -tc "select count(*) from information_schema.tables where table_schema='public'"
Write-Host "Expect 17 tables above. Now run: python -m pytest -q"
