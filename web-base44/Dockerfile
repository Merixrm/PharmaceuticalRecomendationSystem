# ======================================================================
# web-base44 - production image
#
# Stage 1 builds the static site with Vite; stage 2 serves dist/ with
# nginx. The app is built in standalone mode (no VITE_BASE44_APP_ID). Its
# pharmacy pages call the recommendation API under /rec-api/, which
# nginx.conf forwards to the "api" service of docker-compose.yml.
# ======================================================================

# ----------------------------------------------------------------------
# Stage 1: build
# Debian-based (glibc) Node image; Vite 8 needs Node 20.19+ or 22.12+.
# ----------------------------------------------------------------------
FROM node:22-slim AS build

WORKDIR /app

# Install exact dependency versions first so this layer is cached
# until package.json or package-lock.json change.
COPY package.json package-lock.json ./
# Retry dropped downloads patiently, and keep the npm cache between builds
# (BuildKit cache mount), so a retry after a network failure does not
# download every package again.
RUN --mount=type=cache,target=/root/.npm \
    npm ci --no-audit --no-fund --fetch-retries=6 \
        --fetch-retry-mintimeout=20000 --fetch-retry-maxtimeout=120000

COPY . .
RUN npm run build

# ----------------------------------------------------------------------
# Stage 2: serve
# ----------------------------------------------------------------------
FROM nginx:stable-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD wget -q --spider http://127.0.0.1/ || exit 1
