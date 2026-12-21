# API Laravel de test (Railway). SQLite ephemere : base migree + seed au demarrage.
FROM composer:2 AS vendor
WORKDIR /app
COPY composer.json composer.lock ./
RUN composer install --no-dev --no-scripts --no-autoloader --prefer-dist --no-interaction --ignore-platform-reqs
COPY . .
RUN rm -f bootstrap/cache/*.php && composer dump-autoload --optimize --no-dev --no-scripts

FROM php:8.2-cli
WORKDIR /app
RUN useradd --system --uid 1001 --create-home poc
COPY --from=vendor --chown=poc:poc /app /app
RUN chmod +x docker/start.sh
USER poc
ENV APP_ENV=production APP_DEBUG=false LOG_CHANNEL=stderr \
    DB_CONNECTION=sqlite PHP_CLI_SERVER_WORKERS=4 PORT=8080
EXPOSE 8080
CMD ["sh", "docker/start.sh"]
