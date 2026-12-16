# Проверки RuleShift Demo

Команды запускаются из корня репозитория. В тестах только вымышленные данные. Сценарии используют временный локальный HTTP-сервер, а не рабочие интеграции.

```sh
node qa/demo-sources-regression.cjs
node qa/queue-reset-regression.cjs
node qa/timezone-regression.cjs
python -m pip install playwright
python -m playwright install chromium
python qa/journey.py
```

Чтобы использовать уже установленный Chromium, передайте путь в переменной BROWSER_BIN. Для записи подробных результатов задайте путь в REPORT_JSON. Проверки браузера включают памятку, версии базы, импорт, очередь, апелляции, буфер обмена и запрет устаревшей записи во второй вкладке.

Настоящий Safari на iPhone этой проверкой не охвачен. Это проверка работы интерфейса и кода, а не замер удобства с участниками.
