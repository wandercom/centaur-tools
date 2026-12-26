FROM node:22-alpine@sha256:83d923b3c7447fd998cbada9d918d67f64efc7375a104f4ce681f0e8cd496400 AS build
WORKDIR /app
COPY package*.json ./
ARG TARGETPLATFORM
RUN test "$TARGETPLATFORM" = linux/amd64 && npm ci
COPY . .
RUN npm run build

FROM node:22-alpine@sha256:83d923b3c7447fd998cbada9d918d67f64efc7375a104f4ce681f0e8cd496400
WORKDIR /app
COPY --from=build /app/dist ./dist
COPY --from=build /app/node_modules ./node_modules
COPY package.json start.mjs ./
COPY src/hosting.mjs ./src/

ENV HOST=0.0.0.0
ENV PORT=8080

EXPOSE 8080
CMD ["node", "start.mjs"]
