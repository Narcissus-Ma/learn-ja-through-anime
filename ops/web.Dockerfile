FROM node:22.14.0-alpine3.21 AS development
WORKDIR /app
RUN corepack enable && corepack prepare pnpm@10.30.2 --activate
COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY index.html vite.config.ts tsconfig.json postcss.config.js ./
COPY src ./src
COPY public ./public
COPY scripts/verify-private-build.mjs ./scripts/verify-private-build.mjs

FROM development AS build
RUN pnpm build && node scripts/verify-private-build.mjs dist --without-source

FROM nginx:1.28.0-alpine3.21 AS production
COPY ops/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
