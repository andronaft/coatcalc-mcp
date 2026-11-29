# CoatCalc для ChatGPT: що далі (26.11.2026)

Сервер готовий. Локально пройшли всі 8 перевірок для рев'ю (5 позитивних і 3 негативні), а також 8 юніт-тестів.
Додано маршрути `/.well-known/openai-apps-challenge` (для перевірки домену) і `/health`, а також захист від чужого Host.

**Хостинг: твій VPS**, той самий, що віддає zhukovskyi.space. Окремо платити не треба. Адреса:
`https://mcp.zhukovskyi.space/mcp`.

## Кроки

| # | Хто | Що | Час |
|---|---|---|---|
| 1 | Андрій | Cloudflare → DNS → додати `A`-запис `mcp` → `45.76.92.208`, Proxied (помаранчева хмарка) | 2 хв |
| 2 | Андрій або я (з твого «так») | Залити папку на VPS і запустити `deploy/install.sh`: попросить sudo-пароль, його вводиш ти | 5 хв |
| 3 | я | Перевірити `https://mcp.zhukovskyi.space/health` і прогнати 8 кейсів на живому сервері | 5 хв |
| 4 | я | Додати на сайт дві сторінки: `chatgpt-privacy.html` і `chatgpt-terms.html` (у my_space на окремій гілці). Деплой сайту — з твого «так» | 15 хв |
| 5 | Андрій | platform.openai.com → Apps/Plugins → New → Connect MCP server → URL вище, Auth: **None**. Портал видасть токен перевірки домену | 5 хв |
| 6 | Андрій → я | Надсилаєш мені токен. Я кладу його в `/etc/coatcalc-mcp.env` і перезапускаю сервер, ти тиснеш «Verify» | 2 хв |
| 7 | Андрій | Записати відео ~2 хв: ChatGPT, 3 стартові промпти, видно відповіді. Завантажити на YouTube як Unlisted, вставити посилання | 15 хв |
| 8 | Андрій | Заповнити картку: тексти беремо з `SPEC.md` і `plugin.draft.json`, тест-кейси з `SPEC.md`. Далі **Submit** | 15 хв |

## Що перевірити перед кроком 2 (н/п)

- Python на VPS має бути 3.10 або новіший: `python3 --version`.
- Сертифікат Cloudflare на сервері має покривати `*.zhukovskyi.space`:
  `sudo openssl x509 -in /etc/ssl/cloudflare/zhukovskyi.space/cert.pem -noout -ext subjectAltName`.
  Якщо там тільки `zhukovskyi.space`, то в Cloudflare → SSL → Origin Server треба створити новий сертифікат з wildcard.

## Файли

- `deploy/install.sh`: ставить сервер у `/opt/coatcalc-mcp` як systemd-сервіс на порту 8810 і підключає nginx.
- `deploy/coatcalc-mcp.service` і `deploy/nginx-mcp.zhukovskyi.space.conf`.
- `privacy-draft.md` і `terms-draft.md`: тексти сторінок.
- `plugin.draft.json`: поля картки, URL уже вписані.

## Стан на 26.11.2026, ніч

- **Зроблено:** сервер працює на VPS (`systemctl status coatcalc-mcp`, порт 8810, nginx `mcp.zhukovskyi.space`).
  Для цього на VPS поставлено пакет `python3.10-venv`. `https://mcp.zhukovskyi.space/health` відповідає ok, і всі 8
  кейсів на живому сервері дають ті самі числа, що й локально.
- **Сторінки privacy і terms:** закомічені в my_space на гілці `site/coatcalc-chatgpt-policies` (коміт `663b9cf`).
  Ще не злиті в `main` і не задеплоєні. Пробний прогін rsync показав, що зміняться лише сторінки CoatCalc,
  sitemap і llms-full, а видалень немає.
- **Токен OpenAI:** `sudo sh -c 'echo OPENAI_APPS_CHALLENGE=<токен> > /etc/coatcalc-mcp.env' && sudo systemctl restart coatcalc-mcp`

## Портал змінився: тепер завантажуємо ZIP (26.11.2026)

Кнопки «Connect MCP server» більше немає. Тепер у Plugins завантажують ZIP-архів у форматі Agent Plugins.
- Архів: `chatgpt-app/plugin-zip/coatcalc-plugin.zip`, у ньому `plugin.json`, `mcp.json` і `assets/logo.png`.
  Файли перевірені за схемами з agent-plugins.org.
- Адреса MCP-сервера записана в `mcp.json`. Тест-кейси (5+3) лежать у `plugin.json` → `review.test_cases`.
- Посилання на відео демо (`review.demo_recording_url`) додамо, коли відео буде. Тоді архів треба буде завантажити ще раз.
- Іконка взята з `coatcalc-app`, гілка main, коміт `1bdc5e5` (`fastlane/.../icon.png`, 512×512).

## 26.11.2026, ранок

- Сторінки `/apps/coatcalc/chatgpt-privacy/` і `/chatgpt-terms/` викладені: main `71886e1`, деплой з чистої гілки.
  Обидві відповідають 200.
- Сервер: запит GET на `/mcp` тепер відразу отримує 405, а раніше висів відкритий потік і браузер показував помилку.
  Дозволено Origin `platform.openai.com` і `openai.com`. Додаткові Origin задаються через env `EXTRA_ALLOWED_ORIGINS`.
