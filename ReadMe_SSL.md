mkdir agent_frontend/certs && cd agent_frontend/certs

# 產生私鑰 (privkey.pem)
openssl genrsa -out privkey.pem 2048

# 產生憑證 (fullchain.pem)，有效期 365 天
openssl req -new -x509 -key privkey.pem -out fullchain.pem -days 3650



常見輸入說明

Country Name (2 letter code)
→ 你的國家代碼，例如台灣就是 TW。

State or Province Name
→ 省份或縣市，像是 Taipei。

Locality Name
→ 更細的地區，例如 Neihu、Banqiao。

Organization Name
→ 組織或公司名稱，例如 Compal 或 Personal。

Organizational Unit Name
→ 部門，例如 IT 或 AI Team。

Common Name (e.g. server FQDN or YOUR name)
→ 這個最重要 ⚠️

如果要對外用 → 輸入你的 網域名稱（例如 myapp.com）。

如果只是測試 → 可以輸入你的 伺服器 IP（例如 10.109.35.10）。

如果只在本機用 → 輸入 localhost。

Email Address
→ 可以隨便填，或直接留空。