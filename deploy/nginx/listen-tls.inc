# 明文监听仅供容器自身健康检查，不发布到宿主。
listen 127.0.0.1:80;
listen 443 ssl;
ssl_certificate /run/secrets/fullchain.pem;
ssl_certificate_key /run/secrets/privkey.pem;
ssl_protocols TLSv1.2 TLSv1.3;
ssl_session_cache shared:SmartResume:10m;
ssl_session_timeout 10m;
ssl_session_tickets off;
