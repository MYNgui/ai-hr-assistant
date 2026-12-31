FROM node:24-bookworm-slim AS deps
WORKDIR /srv
ENV NEXT_TELEMETRY_DISABLED=1
COPY package*.json ./
RUN npm ci --no-fund --no-audit
FROM deps AS app
COPY . .
ENV API_ORIGIN=http://backend:8000
ARG NEXT_PUBLIC_BUILD_SHA=local
RUN npm run typecheck && npm run build

FROM node:24-bookworm-slim AS runtime
WORKDIR /srv
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=3000
COPY --from=app --chown=node:node /srv/.next/standalone ./
COPY --from=app --chown=node:node /srv/.next/static ./.next/static
USER node
CMD ["node","server.js"]


