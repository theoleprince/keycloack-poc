# Keycloak de test (Railway). Le realm DEV est importe au demarrage, avec
# l'URL publique de l'API (attribut api_url) et le secret laravel-importer
# injectes au build (variables Railway du service = build args).
FROM alpine:3.20 AS realm
ARG API_PUBLIC_URL
ARG KC_IMPORTER_SECRET
COPY realm-plateforme.json /realm.json
RUN test -n "$API_PUBLIC_URL" && test -n "$KC_IMPORTER_SECRET" \
 && sed -i -e "s#http://10.0.2.2:8000#${API_PUBLIC_URL}#g" \
           -e "s#dev-only-importer-secret-CHANGE-ME#${KC_IMPORTER_SECRET}#g" /realm.json \
 && ! grep -q "10.0.2.2\|dev-only-importer" /realm.json

FROM quay.io/keycloak/keycloak:26.7.5 AS builder
ENV KC_DB=postgres KC_HEALTH_ENABLED=true
RUN /opt/keycloak/bin/kc.sh build

FROM quay.io/keycloak/keycloak:26.7.5
COPY --from=builder /opt/keycloak/ /opt/keycloak/
COPY --from=realm /realm.json /opt/keycloak/data/import/realm-plateforme.json
ENV KC_HTTP_ENABLED=true KC_HTTP_PORT=8080 KC_PROXY_HEADERS=xforwarded \
    JAVA_OPTS_KC_HEAP="-XX:MaxRAMPercentage=70"
EXPOSE 8080
ENTRYPOINT ["/opt/keycloak/bin/kc.sh"]
CMD ["start", "--optimized", "--import-realm"]
