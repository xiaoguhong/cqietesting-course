# 部署文档 5：Nginx 与前端构建与部署

学号：249970221　姓名：刘伟俊　环境负责人：赵启明

## 1. 目标

构建 Vue3 前端生产包，由 Nginx 托管静态资源并反向代理 `/prod-api/` 至 Gateway，对外提供统一入口 `http://127.0.0.1:8090/`。

## 2. 前端构建

源码：`D:\task\MIX_LAB\cqie-ruoyi\RuoYi-Cloud-Vue3-master`；生产环境变量 `.env.production` 设置 `VITE_APP_BASE_API=/prod-api`。

```bash
cd /d/task/MIX_LAB/cqie-ruoyi/RuoYi-Cloud-Vue3-master
npm config set registry https://registry.npmmirror.com
npm install --no-audit --no-fund
npm run build:prod
# 产物 dist/ 约 5.7 MB，复制到 deploy-ruoyi/frontend/
cp -r dist/. "C:/Users/30128/WorkBuddy/2026-12-21-09-13-18/deploy-ruoyi/frontend/"
```

## 3. Nginx 配置与部署

`deploy-ruoyi/nginx.conf`：

```nginx
server {
    listen 80;
    server_name _;
    root /usr/share/nginx/html;
    index index.html;
    client_max_body_size 10m;

    location /prod-api/ {
        proxy_pass http://ruoyi-gateway:8080/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_connect_timeout 30s;
        proxy_read_timeout 120s;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

容器：`nginx:alpine`，容器名 `ruo-nginx`，宿主端口 `8090:80`，挂载 `./frontend` 为静态根目录、`./nginx.conf` 为默认站点配置，`depends_on: ruoyi-gateway`。`/prod-api/` 前缀在反代至网关时被剥离，与网关路由定义一致；`try_files` 支撑 Vue Router history 模式刷新。

```bash
cd deploy-ruoyi
docker compose up -d --force-recreate ruoyi-nginx
```

## 4. 验证与本机浏览器证据

| 验证项 | 结果 |
|---|---|
| 前端首页 | `GET http://127.0.0.1:8090/` → HTTP 200 |
| 反向代理 | `GET /prod-api/code` → HTTP 200，返回验证码图片与 uuid |
| 登录跳转 | 提交验证码后进入 `/index`，加载左侧菜单与首页组件 |
| 业务路由 | `/system/user` 直接访问刷新正常，展示 System 服务数据 |

**证据 5-1：Nginx 托管的前端登录页（含 Gateway 验证码）**

![若依登录页](证据截图/03-ruoyi-login.png)

**证据 5-2：前端后台首页与业务路由页面**

![若依后台首页](证据截图/04-ruoyi-home.png)

**证据 5-3：用户管理页面（静态资源 + 反代 + 后端接口全链路）**

![用户管理](证据截图/05-ruoyi-user.png)
