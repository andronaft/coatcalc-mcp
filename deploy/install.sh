#!/usr/bin/env bash
# Run ON THE VPS from the uploaded folder (scp -r coatcalc-mcp linuxuser@<vps>:~/). Asks for sudo.
set -euo pipefail
cd "$(dirname "$0")/.."
sudo mkdir -p /opt/coatcalc-mcp && sudo chown "$USER" /opt/coatcalc-mcp
cp server.py coatcalc_core.py requirements.txt LICENSE /opt/coatcalc-mcp/
python3 -m venv /opt/coatcalc-mcp/.venv
/opt/coatcalc-mcp/.venv/bin/pip install -q -r /opt/coatcalc-mcp/requirements.txt
# The service runs as a DynamicUser, so it reads these files as "other".
chmod -R a+rX /opt/coatcalc-mcp
sudo cp deploy/coatcalc-mcp.service /etc/systemd/system/
sudo touch /etc/coatcalc-mcp.env && sudo chmod 600 /etc/coatcalc-mcp.env
sudo systemctl daemon-reload && sudo systemctl enable --now coatcalc-mcp
sudo cp deploy/nginx-mcp.zhukovskyi.space.conf /etc/nginx/sites-available/
sudo ln -sf ../sites-available/nginx-mcp.zhukovskyi.space.conf /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sleep 2 && curl -fsS http://127.0.0.1:8810/health && echo " <- server up"
