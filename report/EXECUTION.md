# Полный цикл: результаты запуска

[Подтверждённый запуск GitHub Actions](https://github.com/markov404/pipeline-lab/actions/runs/48060772299).

Среда — временный GitHub-hosted Ubuntu runner. На нём реально запущены Docker Compose, PostgreSQL, JCR и приложение. Это не запуск на Windows-компьютере студента.

| Действие | Версия | Время скрипта | Журнал |
| --- | --- | ---: | --- |
| Проверка релизного тега | 0.1.0 | 16.052 с | [JSON](evidence/release-0.1.0.json) |
| Выпуск через staging → release | 1.0.0 | 20.684 с | [JSON](evidence/release-1.0.0.json) |
| Выпуск версии с новым полем | 1.0.1 | 19.528 с | [JSON](evidence/release-1.0.1.json) |
| Откат без сборки | 1.0.0 | 16.19 с | [JSON](evidence/rollback-1.0.0.json) |
| Восстановление новой версии | 1.0.1 | 16.374 с | [JSON](evidence/rollback-1.0.1.json) |

Замеры включают скачивание, команды CLI/Compose и ожидание готовности приложения. Время получения исходников и сборки CI в них не входит.

## Ответы приложения

[http-1.0.0.json](evidence/http-1.0.0.json):

```json
{"service": "demo-app", "version": "1.0.0"}
```

[http-1.0.1.json](evidence/http-1.0.1.json):

```json
{"deployment": "release", "service": "demo-app", "version": "1.0.1"}
```

[http-after-rollback.json](evidence/http-after-rollback.json):

```json
{"service": "demo-app", "version": "1.0.0"}
```

[final-health.json](evidence/final-health.json):

```json
{"status": "ok"}
```

## Promotion и работающий контейнер

Image ID до и после promotion совпадает ([вывод Docker](evidence/promoted-image-ids.txt)):

```text
sha256:acf9f063560109afdea5a7d8f6f4fa43f3ba01ed183902106a97d43cbd80ddc7
```

Список файлов release-репозитория и результат JFrog CLI находятся в журналах выпусков. Четыре репозитория созданы в веб-интерфейсе бесплатного JCR ([вывод настройки](evidence/registry-setup.txt)); скриншоты интерфейса находятся в evidence/jcr-*.png.

[Итоговый docker compose ps](evidence/final-compose-ps.txt) подтверждает состояние контейнера после восстановления 1.0.1. После сохранения результатов временные контейнеры runner остановлены отдельным cleanup-шагом.

## Что показать преподавателю

Для повторения на своём компьютере: освободить место для Docker, запустить стенд по README, выполнить `python scripts/release.py 1.0.0`, затем `python scripts/release.py 1.0.1` и `python scripts/release.py 1.0.0 --deploy-only`. Образы уже опубликованы; локальная сборка не нужна. При очной демонстрации можно создать следующий Git-тег и повторить выпуск после зелёного CI.
