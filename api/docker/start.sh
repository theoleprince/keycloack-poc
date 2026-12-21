#!/bin/sh
set -e
mkdir -p storage/framework/cache storage/framework/sessions storage/framework/views storage/logs bootstrap/cache
NEW_DB=0
[ -f database/database.sqlite ] || { touch database/database.sqlite; NEW_DB=1; }
php artisan package:discover --ansi
php artisan config:cache
php artisan migrate --force
[ "$NEW_DB" = 1 ] && php artisan db:seed --force
exec php artisan serve --no-reload --host=0.0.0.0 --port="${PORT:-8080}"
