FROM node:20-bookworm-slim AS dependencies
WORKDIR /app
COPY client/package.json client/package-lock.json ./
RUN npm ci

FROM dependencies AS builder
COPY client/ ./
ENV NEXT_TELEMETRY_DISABLED=1 \
    API_URL=http://api:8000/api
RUN npm run build

FROM node:20-bookworm-slim AS runner
ARG APP_RELEASE_COMMIT=unknown
LABEL org.opencontainers.image.revision=$APP_RELEASE_COMMIT
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    HOSTNAME=0.0.0.0 \
    PORT=3000
WORKDIR /app
COPY --from=builder --chown=node:node /app/package.json /app/package-lock.json ./
COPY --from=builder --chown=node:node /app/next.config.mjs ./
COPY --from=builder --chown=node:node /app/node_modules ./node_modules
COPY --from=builder --chown=node:node /app/.next ./.next
COPY --from=builder --chown=node:node /app/app ./app
COPY --from=builder --chown=node:node /app/lib ./lib
USER node
EXPOSE 3000
CMD ["npm", "run", "start", "--", "--hostname", "0.0.0.0"]
