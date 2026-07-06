# Астролябия · ResearchOS 2

Локальный интерактивный кокпит. stdlib-only (никаких зависимостей!).

- Запуск: `python3 astrolabe/server.py` → http://127.0.0.1:4816
- Пишет ТОЛЬКО в: ideas/inbox.md, predictions.md, calendar/deadlines.md,
  astrolabe/constellations.json — каждый write = атомарная запись + git commit.
- Убить демона безопасно всегда: канонические файлы — единственная правда.
- Фаза 1 (сервер+Утро+записи) готова; Фаза 2 (Вечер/Неделя полностью, здоровье),
  Фаза 3 (launchd + SwiftBar) — по брифу OPUS_astrolabe_app_plan.md.
