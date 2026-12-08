# Pipeline lab — семинар наставника

[![ci](https://github.com/markov404/pipeline-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/markov404/pipeline-lab/actions/workflows/ci.yml)

Выполнение лабораторной: **[отчёт](report/REPORT.md)**, **[исходные подтверждения](report/evidence/)**, **[workflow](.github/workflows/ci.yml)**. Основа — [репозиторий преподавателя](https://github.com/vladoky/pipeline-lab-students); исходные условия сохранены в [ASSIGNMENT.md](ASSIGNMENT.md).

## Как запустить

Проверка приложения (Python 3.12):

```powershell
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -r app/requirements-dev.txt
./.venv/Scripts/python.exe -m ruff check app scripts
./.venv/Scripts/python.exe -m pytest -v
```

Локальный реестр (Docker Desktop, Linux containers):

```powershell
python scripts/init_local.py
docker compose -p mentor-pipeline up -d
# Дождаться готовности http://localhost:8082
python -m pip install playwright
python -m playwright install chromium
python scripts/registry_setup.py --browser
```

Настройка через браузер создаёт `docker-ghcr` (remote), `docker` (virtual), `docker-staging-local` и `docker-release-local`. Можно создать их вручную по инструкциям занятия 1 и задания 6. В бесплатном JCR используем веб-интерфейс: REST-запрос создания репозитория на проверенной версии ограничен лицензией Pro. Пакет GHCR публичный, используется анонимное чтение. При первом запуске скрипт принимает EULA JCR — сначала ознакомьтесь с ней в интерфейсе.

Установите [JFrog CLI](https://jfrog.com/getcli/) в `.tools/jf.exe` для Windows или `.tools/jf` для Linux. Выпуск после зелёного CI по тегу и откат:

```powershell
python scripts/release.py 1.0.0
python scripts/release.py 1.0.0 --deploy-only
```

Скрипт берёт существующий образ через remote-кэш, отправляет в staging, выполняет `jf rt docker-promote --copy=true`, скачивает из release и запускает Compose. При `--deploy-only` выполняется только деплой сохранённого образа. Проверяются HTTP-статус, JSON и точная версия; журнал сохраняется в `report/evidence/`.

Первый вход в JCR — учебные `admin / password`. Если мастер требует сменить пароль, скрипт создаёт случайный локальный пароль и сохраняет его в игнорируемом файле `.local/registry-credentials.json`; release-скрипт читает его автоматически. PostgreSQL использует учебный пароль из шаблона. Порты доступны через `127.0.0.1`. Для своего стенда можно задать `ARTIFACTORY_USER`, `ARTIFACTORY_PASSWORD`. Адреса — `localhost:8081` и `localhost:8082`.

Индивидуальный ключ JCR создаётся в `.local/master.key`. Ключи, Docker credentials, `.env`, настройки CLI и виртуальное окружение игнорируются Git. Ключ из истории преподавательского шаблона не включён в собственную историю.

Образы получают тег `sha-<полный SHA>`, а релизы — semver без `v`. `latest` назначается на main и semver-релизах. Деплой и откат используют фиксированные версии. Полный Trivy-отчёт включает HIGH/CRITICAL без исправлений; блокирующая проверка останавливает публикацию при наличии исправляемых HIGH/CRITICAL. В `.trivyignore` CVE не подавляются.

## Результат проверки

[Полный цикл](https://github.com/markov404/pipeline-lab/actions/runs/48060772299) прошёл на временном Ubuntu runner: три релиза через Artifactory, promotion, деплой и откат за 16,19 секунды. [Подробные результаты](report/EXECUTION.md). После проверки временные контейнеры остановлены. Для локального повтора на Windows необходимо свободное место под Docker: первоначальная попытка остановилась из-за заполненного C:.
