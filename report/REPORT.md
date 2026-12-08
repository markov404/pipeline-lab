# Отчёт по лабораторной работе

Репозиторий: https://github.com/markov404/pipeline-lab

Выполнены занятие 1 и задания 1–8 занятия 2. [Полный интеграционный запуск](https://github.com/markov404/pipeline-lab/actions/runs/48060772299) прошёл, включая отдельную проверку всех сохранённых результатов. [Журнал выпусков и отката](EXECUTION.md) содержит HTTP-ответы, времена выполнения и подтверждение совпадения Image ID.

![Полный цикл: успешный запуск](evidence/full-cycle.png)

Основа — материалы преподавателя [pipeline-lab-students](https://github.com/vladoky/pipeline-lab-students). Все указанные прогоны выполнены в собственном репозитории. Локальные журналы дополняют подтверждения GitHub Actions.

Среда: исходные тесты запускались на Windows, CI — на Python 3.12 / Ubuntu. Полный контейнерный стенд проверен на отдельном GitHub-hosted Linux runner. Локальная установка JCR на Windows прервалась при распаковке из-за заполненного диска C и перехода Docker-хранилища в read-only. Workflow `full-cycle.yml` запускает Docker Compose-стенд с собственными PostgreSQL, JCR и приложением, доступными через localhost внутри runner. Скриншоты JCR и журналы деплоя относятся к этой среде.

## Занятие 1

Локально прошли `ruff check app scripts` и три теста `pytest`. В GitHub Actions выполнена цепочка `lint-test → docker → smoke`. Smoke скачивает образ текущего коммита из GHCR, проверяет HTTP-статус, JSON `/health`, имя сервиса и точную версию `/`.

- [Первый запуск на Python 3.8: security gate остановил публикацию](https://github.com/markov404/pipeline-lab/actions/runs/48047051960).
- [После обновления базы: осталась одна исправляемая HIGH-находка](https://github.com/markov404/pipeline-lab/actions/runs/48047395734).
- [После исправления: вся цепочка зелёная](https://github.com/markov404/pipeline-lab/actions/runs/48048173571).

Скриншоты: [репозиторий](evidence/repository.png), [зелёный CI](evidence/ci-green.png), [пакет GHCR](evidence/ghcr.png). Исходные JSON Trivy — в каталогах `trivy-baseline`, `trivy-updated`, `trivy-fixed`.

## Задание 1. Кэш

В `actions/setup-python` включён `cache: pip`, ключ зависит от файлов зависимостей. Для Docker используются Buildx и `cache-from: type=gha`, `cache-to: type=gha,mode=max`.

Публикация выполняется `docker/build-push-action`: теги и build-args совпадают со стадией проверки, слои повторно используются. Время всей джобы зависит также от загрузки базы Trivy и выгрузки отчётов, поэтому отдельно сравниваем шаг сборки. Численные результаты приведены в итоговом журнале выполнения.

Для замера взята одна ревизия `bf11329ba92f3a8d2273e0728fa778d1cc49803f`, одинаковые Dockerfile и зависимости. Первый запуск вручную отключает чтение сохранённых слоёв (`build_cache=false`), второй включает его:

| Замер | Шаг сборки | Вся джоба docker | Подтверждение |
| --- | ---: | ---: | --- |
| Без чтения кэша слоёв | 16 с | 77 с | [Запуск](https://github.com/markov404/pipeline-lab/actions/runs/48049740904), [скриншот](evidence/cache-cold.png), [JSON](evidence/cache-cold.json) |
| С кэшем слоёв | 5 с | 47 с | [Запуск](https://github.com/markov404/pipeline-lab/actions/runs/48050087503), [скриншот](evidence/cache-warm.png), [JSON](evidence/cache-warm.json) |

Второй прогон быстрее, потому что BuildKit повторно использует неизменившиеся слои установки системных и Python-зависимостей.

## Задание 2. Версия из Git-тега

Workflow реагирует на `v*`. `docker/metadata-action` формирует полный `sha-…`, semver без `v` и `latest`. На main используется raw-правило, для semver — автоматический latest (`flavor: latest=auto`). Поэтому релиз `v0.1.0` получает `0.1.0` и `latest`, как требует проверка из условия. Для обычной учебной ветки latest не создаётся.

`APP_VERSION` равен SHA на ветке и `github.ref_name` без начального `v` на релизе. Smoke сравнивает значение целиком.

Подтверждения: [список тегов из публичного GHCR](evidence/ghcr-tags.json), [CI по v0.1.0](https://github.com/markov404/pipeline-lab/actions/runs/48048703101), [проверка версии 0.1.0 после доставки через Artifactory](evidence/release-0.1.0.json).

## Задание 3. Trivy и исправления

| Состояние | HIGH в полном отчёте | CRITICAL в полном отчёте | Исправляемые HIGH/CRITICAL |
| --- | ---: | ---: | ---: |
| Исходный Python 3.8 | 148 | 9 | 72 |
| Python 3.12, обновлены Debian и Flask | 48 | 0 | 1 |
| Удалены ненужные runtime-инструменты сборки | 47 | 0 | 0 |

Часть находок не имеет доступного исправления: исправленная версия пакета для данного дистрибутива ещё не выпущена. `ignore-unfixed: true` исключает их из блокирующей проверки, но отдельный полный JSON сохраняет их для анализа. Они не объявляются безопасными и пересматриваются при обновлении образа.

Оставшаяся исправляемая находка: **CVE-2025-47273**, **setuptools 70.3.0**, исправление — **78.1.1**. После установки свежего setuptools сканер всё ещё обнаруживал старую копию сборочных инструментов. Для запуска установленного Flask не нужны pip, setuptools и ensurepip, поэтому они удалены из runtime. Повторный Trivy-прогон подтвердил устранение находки.

Обновлены пакеты Debian и Flask. Плюс исправления — отсутствие исключения для уязвимого компонента. Для установки новых пакетов теперь нужно пересобрать образ, что соответствует выбранному процессу выпуска.

`.trivyignore` содержит только комментарии о пересмотре политики; подавленных CVE нет. Сохранены `severity: CRITICAL,HIGH` и `exit-code: '1'`. Зелёный gate не означает, что полный отчёт пуст.

## Задание 4. Три ошибки в workflow

Эксперимент выполнен в `exercise/broken-pipeline`.

| Ошибка | Исправление | Подтверждение |
| --- | --- | --- |
| Лишний отступ у `- run: ruff check app` | Выровнен с остальными шагами | [Ошибка YAML](https://github.com/markov404/pipeline-lab/actions/runs/48047567832) |
| Имя образа содержит `DEMO-APP` | Заменено на строчное `pipeline-lab` | [Ошибка сборки](https://github.com/markov404/pipeline-lab/actions/runs/48047865872) |
| Перед push нет входа GHCR | Добавлен `docker/login-action` с `GITHUB_TOKEN` | [Ошибка anonymous token / 403](https://github.com/markov404/pipeline-lab/actions/runs/48048030668) |

[Итоговый зелёный запуск](https://github.com/markov404/pipeline-lab/actions/runs/48048310568), [скриншот](evidence/broken-fixed.png). После него `broken.yml` удалён коммитом `6b42f90`; дублирующего workflow в актуальной конфигурации нет.

## Задание 5. Smoke-тест

Образ публикуется с `sha-${github.sha}`, а smoke скачивает точный digest из результата публикации. Это исключает гонку: одна ревизия может одновременно собираться по main и по релизному тегу с разными `APP_VERSION`. В `scripts/smoke.py` есть повторные попытки при старте; неверный HTTP-статус, JSON или версия завершают процесс ненулевым кодом. Ошибка не скрывается через `|| true`.

Отрицательная проверка — в `exercise/smoke-failure`: `/health` временно возвращает HTTP 500 с прежним JSON. Исходный тест преподавателя проверял только JSON и пропустил такой дефект; smoke проверяет реальный HTTP-ответ. [Он действительно упал](https://github.com/markov404/pipeline-lab/actions/runs/48048811547), затем эндпоинт восстановлен и [прогон прошёл](https://github.com/markov404/pipeline-lab/actions/runs/48049438423). В main исходный тест дополнен проверкой HTTP-статуса.

Отдельно обнаружена и исправлена гонка тегов при одновременных main/tag-сборках: [пример отказа проверки версии](https://github.com/markov404/pipeline-lab/actions/runs/48050339405). Переключение smoke на digest сохраняет связь с конкретным проверяемым артефактом.

## Задание 6. Promotion

Источник поступает через virtual `docker` → remote `docker-ghcr`, затем отправляется в `docker-staging-local`. Команда:

```text
jf rt docker-promote pipeline-lab docker-staging-local docker-release-local --source-tag=1.0.0 --target-tag=1.0.0 --copy=true
```

Три позиционных аргумента — имя образа, исходный и целевой репозитории. `--source-tag` выбирает версию, `--copy=true` сохраняет её в staging. Без `--copy` образ перемещается.

Promotion переносит уже проверенный артефакт внутри Artifactory без пересборки. В release поступает тот же образ, который прошёл проверки. Отдельные права staging/release позволяют ограничить выпуск; здесь используется учебный локальный администратор. Push сразу в release обходит этап staging и контроль допуска.

Подтверждения: [настройка четырёх репозиториев](evidence/jcr-repositories.png), [remote GHCR](evidence/jcr-config-docker-ghcr.png), [remote подключён к virtual](evidence/jcr-config-docker.png), [вывод JFrog CLI и список release-файлов](evidence/release-1.0.0.txt). [Image ID в staging и release совпадает](evidence/promoted-image-ids.txt).

## Задание 7. Откат

`python scripts/release.py 1.0.0 --deploy-only` выбирает сохранённый образ и проверяет `/health` и `/`. Исходники не меняются, сборка не запускается. Измерения времени и HTTP-ответы приведены в журнале выполнения.

Выпуск `1.0.1` через staging/release занял **19,528 с**, откат к `1.0.0` — **16,190 с**. Для сравнения, сами CI-прогоны выпуска включают также линтер, тесты, сборку и Trivy и занимают дольше. После отката `/` снова вернул `version: 1.0.0`, а добавленное в `1.0.1` поле `deployment` исчезло. [Журнал отката](evidence/rollback-1.0.0.json), [HTTP-ответ](evidence/http-after-rollback.json).

При сборке на сервере откат зависел бы от доступности репозиториев пакетов, текущей базы и времени сборки. Даже тот же код при незакреплённых зависимостях может дать другой результат. Реестр хранит конкретный выпущенный артефакт.

`latest` — изменяемый указатель и не определяет предыдущую версию. Для отката используется сохранённый semver. Для строгой неизменяемости в промышленной системе дополнительно фиксируют digest и запрещают перезапись релизных тегов.

## Задание 8. Полный цикл

Выпущены `1.0.0` и `1.0.1`. Вторая версия добавляет видимое поле в `/`. Образы собрал CI; release-скрипты выполнили скачивание, promotion и деплой из release. Проверены `/health`, версия, состояние контейнера и откат; затем восстановлена `1.0.1`. [Полный журнал](EXECUTION.md), [состояние контейнера](evidence/final-compose-ps.txt), [итоговый health](evidence/final-health.json).

- [x] В актуальной конфигурации удалён временный `broken.yml`.
- [x] `.trivyignore` содержит пояснение; исключённых CVE нет.
- [x] [CI ветки](https://github.com/markov404/pipeline-lab/actions/runs/48060768868) и [релиза 1.0.1](https://github.com/markov404/pipeline-lab/actions/runs/48050901110) прошли.
- [x] Compose получает приложение из `docker-release-local`.
- [x] Откат к `1.0.0` занял меньше минуты.

В интеграционном workflow явно включён Bash с `pipefail`: передача вывода через `tee` сохраняет ошибочный код команды. Дополнительный `scripts/verify_cycle.py` проверяет содержимое результатов: успешность всех выпусков, версии HTTP-ответов, новое поле и его исчезновение при откате, health и совпадение Image ID.
