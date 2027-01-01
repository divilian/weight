# Calorie service

The service stores food entries in MariaDB under their local calendar date. It adds explicit calorie amounts and fixed presets directly. For other entries, it sends the food description to OpenAI for an estimate. Edit `foods.json` and restart the service to update shorthand. Use a number for a fixed amount or a string for a recipe the model should estimate.

## Set up MariaDB

Run these commands from the checkout on the server. Check the local MariaDB socket and create the database and application account as an administrator. Use a unique password in place of `REPLACE_WITH_PASSWORD`.

```bash
sudo mariadb -Nse 'SELECT @@socket'
sudo env MYSQL_HISTFILE=/dev/null mariadb
```

```sql
CREATE DATABASE calories CHARACTER SET utf8mb4;
CREATE USER 'calories_app'@'localhost' IDENTIFIED BY 'REPLACE_WITH_PASSWORD';
GRANT SELECT, INSERT ON calories.* TO 'calories_app'@'localhost';
```

Exit the SQL shell and install the table as the administrator.

```bash
sudo mariadb calories < server/schema.sql
```

## Configure and start the service

Use Python 3.10 or newer and run Gunicorn from an unprivileged account. Save the environment file outside the checkout with mode `0600`.

```bash
umask 077
mkdir -p "$HOME/.config/calories"
touch "$HOME/.config/calories/server.env"
chmod 600 "$HOME/.config/calories/server.env"
vim "$HOME/.config/calories/server.env"
```

Use the values below as a template. Generate the API token with `openssl rand -hex 32`. The laptop and tablet will use this token. The OpenAI key and MariaDB password stay on the server.

```dotenv
CALORIES_API_TOKEN='REPLACE_WITH_RANDOM_TOKEN'
CALORIES_DB_USER='calories_app'
CALORIES_DB_PASSWORD='REPLACE_WITH_DATABASE_PASSWORD'
CALORIES_DB_SOCKET='/run/mysqld/mysqld.sock'
CALORIES_TIMEZONE='America/New_York'
CALORIES_OPENAI_MODEL='gpt-5-mini'
OPENAI_API_KEY='REPLACE_WITH_OPENAI_API_KEY'
PYTHONDONTWRITEBYTECODE=1
```

Set `CALORIES_DB_SOCKET` to the socket path MariaDB reported. Set `CALORIES_DB_NAME` if you chose a database name other than `calories`.

```bash
cd server
calories_venv="$HOME/.local/share/calories/venv"
python3 -m venv "$calories_venv"
"$calories_venv/bin/python" -m pip install -r requirements.txt
set -a
. "$HOME/.config/calories/server.env"
set +a
"$calories_venv/bin/gunicorn" --no-control-socket --bind 127.0.0.1:8765 \
  --workers 2 --threads 2 'app:create_app()'
```

The command runs in the foreground. To keep Gunicorn running after logout, use the following systemd unit as a template. Substitute your unprivileged service user and the absolute paths to the checkout's `server` directory, the virtual environment, and the private environment file.

```ini
[Unit]
Description=Calorie logging API
After=mariadb.service

[Service]
User=SERVICE_USER
WorkingDirectory=/path/to/checkout/server
EnvironmentFile=/path/to/private/server.env
ExecStart=/path/to/venv/bin/gunicorn --no-control-socket --bind 127.0.0.1:8765 --workers 2 --threads 2 app:create_app()
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

```bash
sudo vim /etc/systemd/system/calories.service
sudo systemctl daemon-reload
sudo systemctl enable --now calories.service
sudo systemctl status calories.service
```

## Route through the existing HTTPS site

In the HTTPS virtual host, forward `/calories/api/` to `127.0.0.1:8765` with the full path and the `Authorization` header intact. Keep port 8765 bound to loopback. For Apache with `mod_proxy` and `mod_proxy_http` enabled, place these rules before any broader proxy rule.

```apache
ProxyPass        /calories/api/ http://127.0.0.1:8765/calories/api/
ProxyPassReverse /calories/api/ http://127.0.0.1:8765/calories/api/
```

For Nginx, use `proxy_pass` without a URI so the path is preserved.

```nginx
location /calories/api/ {
    proxy_pass http://127.0.0.1:8765;
}
```

## API

Both endpoints take `Authorization: Bearer <token>`.

- `GET /calories/api/today` returns `date` and `calories_today`. The total is zero before the first entry of the day.
- `POST /calories/api/entries` takes `Content-Type: application/json`, `Idempotency-Key: <uuid>`, and a body such as `{"entry":"Big Mac"}`. The response contains `id`, `date`, `entry`, `source`, `calories_added`, and `calories_today`. The source is `manual`, `preset`, or `estimate`.

Generate one UUID for each submission. Retry with that same UUID and entry after a timeout. A new entry returns `201`, a replay returns `200`, and using an existing UUID with different text returns `409`. A replay returns the current total for the original entry's date. If the model cannot provide an estimate, the API returns `502`. If MariaDB is unavailable, it returns `503`.

With the environment loaded, test a read through the local listener. The token is passed to `curl` on standard input.

```bash
printf 'Authorization: Bearer %s\n' "$CALORIES_API_TOKEN" |
  curl --fail-with-body --header @- http://127.0.0.1:8765/calories/api/today
```

To log a real entry, use the HTTPS URL for your site. Set `calorie_entry_id` once for the entry and reuse it if you need to retry.

```bash
calorie_entry_id=$(python3 -c 'from uuid import uuid4; print(uuid4())')
printf 'Authorization: Bearer %s\n' "$CALORIES_API_TOKEN" |
  curl --fail-with-body --header @- --header "Idempotency-Key: $calorie_entry_id" \
    --json '{"entry":"250"}' https://example.org/calories/api/entries
```
