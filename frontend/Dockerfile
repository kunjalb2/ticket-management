# Feature 011 frontend image (research D1): multi-stage. The Node toolchain
# exists only in the discarded build stage; the runtime image is nginx plus
# static files only (FR-003). `npm run build` = `tsc --noEmit && vite build`,
# so the strict type gate is enforced by the image build itself.
FROM node:20-alpine AS build

WORKDIR /build
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /build/dist /usr/share/nginx/html

EXPOSE 80
