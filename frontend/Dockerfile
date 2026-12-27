FROM node:22-bookworm-slim AS build
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm,sharing=locked npm ci --no-fund --no-audit --prefer-offline --fetch-retries=2 --fetch-timeout=45000
COPY frontend/index.html frontend/tsconfig.json frontend/vite.config.ts ./
COPY frontend/public/ ./public/
COPY frontend/src/ ./src/
RUN npm test && npm run build

FROM nginx:1.30-alpine
RUN printf 'listen 80;\n' > /etc/nginx/smart-resume-listen.inc
COPY deploy/nginx/default.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist/ /usr/share/nginx/html/
