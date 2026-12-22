# RuoYi-Cloud-Vue3 前端：Node 构建 + Nginx 托管 + /prod-api 反向代理到 Gateway
FROM node:20-alpine AS build
WORKDIR /web
COPY package.json package-lock.json* ./
RUN npm install --registry=https://registry.npmmirror.com
COPY . .
RUN npm run build:prod

FROM nginx:1.27-alpine
ENV TZ=Asia/Shanghai
COPY --from=build /web/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=3s --retries=3 CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1
