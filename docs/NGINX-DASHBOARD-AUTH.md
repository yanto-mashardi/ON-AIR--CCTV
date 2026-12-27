# Single login via Nginx HTTPS

The browser no longer receives or enters the backend token. Deploy the HTML only together with the following proxy configuration. The backend must remain bound to 127.0.0.1. Keep its existing token and systemd credential.

In the HTTPS server for rumahku.gudang-apps.my.id, retain Basic authentication for every location. Redirect HTTP to HTTPS. Add a dedicated API location (do not allow any other location to proxy API requests):

```nginx
location ^~ /api/ {
    auth_basic "ON-AIR Dashboard";
    auth_basic_user_file /etc/nginx/.htpasswd-rumahku;
    if ($http_x_on_air_request != "dashboard") { return 403; }
    include /etc/nginx/on-air-private-token.conf;
    proxy_pass http://127.0.0.1:8767;
    proxy_set_header Authorization "";
    proxy_set_header Host $host;
    client_max_body_size 64m;
    proxy_read_timeout 300s;
    proxy_send_timeout 300s;
}
```

The private include must contain a single proxy_set_header X-On-Air-Token directive with the existing backend token as a safely quoted literal. Create it locally as root, mode 0600; never commit it or paste it into chat. The proxy overwrites any client-supplied token. Do not enable CORS. The custom request header is required to prevent cross-origin form submissions using cached Basic credentials. Reject requests without that header. Do not expose nginx -T output containing the include. The root location must retain Basic auth and must not inject the token. Check nginx -t before reload.

Acceptance: unauthenticated API with custom header returns 401; authenticated API without custom header returns 403; authenticated API with custom header returns 200; direct loopback API without token returns 401. Verify upload, audio preview, source preview, schedule and broadcast controls. No token should appear in HTML or browser requests. Existing direct API clients may continue using their private token on loopback. Do not deploy until CI and these checks pass.
