# Lead Distribution Service

FastAPI сервис для автоматического распределения обращений между операторами с учётом весов и лимитов нагрузки.

## Как запустить

```bash
# Установка зависимостей
pip install -r requirements.txt

# Запуск сервера
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

## Модель данных

### Operator (Оператор)
- `name`: имя оператора
- `max_active_clients`: лимит активных клиентов
- `current_active_clients`: текущее количество активных клиентов  
- `is_active`: флаг активности (может получать новые обращения)

### Client (Лид/Клиент)
- `external_id`: уникальный идентификатор лида (телефон, email)
- `name`: имя клиента (опционально)
- `first_contact_at`/`last_contact_at`: время первого и последнего контактов

### Source (Источник/Бот)
- `name`: название источника (бота)
- `description`: описание источника

### Contact (Обращение/Контакт)
- `client_id`: ссылка на клиента
- `source_id`: источник обращения
- `operator_id`: назначенный оператор (может быть пустым)
- `message`: сообщение клиента
- `status`: статус (pending, assigned, completed, closed)

### OperatorCompetency (Компетенция оператора)
- `operator_id`: оператор
- `source_id`: источник
- `weight`: вес оператора для данного источника

### ClientAssignment (Привязка клиента к оператору)
- `client_id`: клиент
- `operator_id`: оператор
- `is_active`: активна ли привязка
- `assigned_at`/`deactivated_at`: время назначения и деактивации

## Алгоритм распределения

### Как определяется, что обращения принадлежат одному лиду
Система использует `external_id` для уникальной идентификации лида. При поступлении нового обращения:
1. Ищется клиент с таким же `external_id`
2. Если найден - используется существующий клиент
3. Если не найден - создается новый клиент

### Как учитываются веса операторов по источникам
Для каждого источника операторы имеют числовые веса компетенции:
- Расчет вероятностей: `probability = weight / sum(all_weights)`
- Выбор оператора происходит случайным образом с учетом этих вероятностей
- Пример: оператор 1 - вес 10, оператор 2 - вес 30 → вероятности 25% и 75%

### Как учитываются лимиты нагрузки
**Нагрузка оператора** = количество активных клиентов:
- Клиент считается активным, пока есть активная привязка (`ClientAssignment.is_active = True`)
- Один клиент = 1 единица нагрузки, независимо от количества обращений
- Лимит: `max_active_clients` (максимум активных клиентов)
- Оператор участвует в распределении только если `current_active_clients < max_active_clients`

### Что происходит, если подходящих операторов нет
Если нет доступных операторов для источника:
- Обращение создается со статусом "pending" без оператора
- Клиент обновляется (время последнего контакта)
- Система возвращает сообщение "Нет доступных операторов для данного источника"
- Позже обращение можно назначить вручную через API

## API Эндпоинты

### Управление операторами
- `POST /operators/` - создать оператора
- `GET /operators/` - список операторов
- `GET /operators/{id}` - детальная информация оператора
- `PUT /operators/{id}` - обновить оператора
- `DELETE /operators/{id}` - удалить оператора

### Управление источниками и распределением
- `POST /sources/` - создать источник
- `GET /sources/` - список источников
- `GET /sources/{id}` - детальная информация источника
- `GET /sources/{id}/operators` - получить операторов источника с весами
- `POST /sources/{id}/distribution` - настроить распределение по весам

### Регистрация обращения
- `POST /distribute/` - распределить обращение
  ```json
  {
    "client_external_id": "+123456789",
    "source_id": 1,
    "client_name": "John Doe",
    "message": "Hello!"
  }
  ```

### Просмотр состояния
- `GET /clients/` - список клиентов
- `GET /clients/{id}` - детальная информация клиента
- `GET /clients/{id}/details` - детали клиента с обращениями
- `GET /clients/by-external-id/{external_id}` - найти клиента по external_id
- `GET /contacts/` - список обращений
- `GET /stats/system` - общая статистика системы
- `GET /stats/clients` - статистика по клиентам
- `GET /stats/operators` - статистика по операторам

## Пример использования

### 1. Создание операторов
```bash
curl -X POST "http://localhost:8000/operators/" \
  -H "Content-Type: application/json" \
  -d '{"name": "Alice", "max_active_clients": 5}'
```

### 2. Создание источника
```bash
curl -X POST "http://localhost:8000/sources/" \
  -H "Content-Type: application/json" \
  -d '{"name": "Telegram Bot", "description": "Main telegram bot"}'
```

### 3. Настройка распределения
```bash
curl -X POST "http://localhost:8000/sources/1/distribution" \
  -H "Content-Type: application/json" \
  -d '{
    "operator_weights": {
      "1": 10.0,
      "2": 30.0
    }
  }'
```

### 4. Распределение обращения
```bash
curl -X POST "http://localhost:8000/distribute/" \
  -H "Content-Type: application/json" \
  -d '{
    "client_external_id": "+123456789",
    "source_id": 1,
    "client_name": "John Doe",
    "message": "Hello, I need help!"
  }'
```

### 5. Просмотр статистики
```bash
curl "http://localhost:8000/stats/system"
```

## Технологии

- **Python** - язык программирования
- **FastAPI** - веб-фреймворк
- **SQLAlchemy** - ORM (синхронный)
- **SQLite** - база данных (в файле)
- **Pydantic** - валидация данных
- **Uvicorn** - ASGI сервер



