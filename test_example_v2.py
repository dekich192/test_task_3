"""
Пример использования сервиса v2.0 для тестирования
"""
import requests
import time
import json

BASE_URL = "http://localhost:8000"

def test_service_v2():
    # 1. Создаем операторов
    print("Создание операторов...")
    operators = [
        {"name": "Alice", "max_active_clients": 3},
        {"name": "Bob", "max_active_clients": 5},
        {"name": "Charlie", "max_active_clients": 2}
    ]
    
    operator_ids = []
    for op in operators:
        response = requests.post(f"{BASE_URL}/operators/", json=op)
        if response.status_code == 200:
            operator_ids.append(response.json()["id"])
            print(f"Создан оператор: {response.json()['name']}")
    
    # 2. Создаем источники
    print("\nСоздание источников...")
    sources = [
        {"name": "Telegram Bot", "description": "Лиды из Telegram"},
        {"name": "Web Form", "description": "Лиды с веб-формы"}
    ]
    
    source_ids = []
    for src in sources:
        response = requests.post(f"{BASE_URL}/sources/", json=src)
        if response.status_code == 200:
            source_ids.append(response.json()["id"])
            print(f"Создан источник: {response.json()['name']}")
    
    # 3. Настраиваем распределение для источников (новый метод)
    print("\nНастройка распределения для источников...")
    
    # Telegram Bot: Alice - 60%, Bob - 40%
    telegram_config = {
        "source_id": source_ids[0],
        "operator_weights": {
            operator_ids[0]: 6.0,  # Alice
            operator_ids[1]: 4.0   # Bob
        }
    }
    response = requests.post(f"{BASE_URL}/sources/{source_ids[0]}/distribution", json=telegram_config)
    if response.status_code == 200:
        print(f"Настроено распределение для Telegram Bot: {response.json()}")
    
    # Web Form: Bob - 50%, Charlie - 50%
    web_config = {
        "source_id": source_ids[1],
        "operator_weights": {
            operator_ids[1]: 5.0,  # Bob
            operator_ids[2]: 5.0   # Charlie
        }
    }
    response = requests.post(f"{BASE_URL}/sources/{source_ids[1]}/distribution", json=web_config)
    if response.status_code == 200:
        print(f"Настроено распределение для Web Form: {response.json()}")
    
    # 4. Проверяем настройки источников
    print("\nПроверка настроек источников...")
    for source_id in source_ids:
        response = requests.get(f"{BASE_URL}/sources/{source_id}/operators")
        if response.status_code == 200:
            data = response.json()
            print(f"Источник {data['source']['name']}:")
            for op in data['operators']:
                print(f"  - {op['name']}: вес {op['weight']}, активен: {op['is_active']}")
    
    # 5. Распределяем обращения от разных клиентов
    print("\nРаспределение обращений...")
    
    # Первый клиент - Telegram
    response = requests.post(f"{BASE_URL}/distribute/", json={
        "client_external_id": "+123456789",
        "source_id": source_ids[0],
        "message": "First contact from Telegram",
        "client_name": "John Doe"
    })
    if response.status_code == 200:
        result = response.json()
        operator_name = result["assigned_operator"]["name"] if result["assigned_operator"] else "None"
        print(f"Client +123456789 (Telegram): {operator_name} - {result['distribution_reason']}")
        print(f"  Новый клиент: {result['is_new_client']}")
    
    # Второй клиент - Web
    response = requests.post(f"{BASE_URL}/distribute/", json={
        "client_external_id": "john@example.com",
        "source_id": source_ids[1],
        "message": "First contact from Web",
        "client_name": "John Doe"
    })
    if response.status_code == 200:
        result = response.json()
        operator_name = result["assigned_operator"]["name"] if result["assigned_operator"] else "None"
        print(f"Client john@example.com (Web): {operator_name} - {result['distribution_reason']}")
        print(f"  Новый клиент: {result['is_new_client']}")
    
    # Третий клиент - Telegram
    response = requests.post(f"{BASE_URL}/distribute/", json={
        "client_external_id": "+987654321",
        "source_id": source_ids[0],
        "message": "First contact from Telegram",
        "client_name": "Jane Smith"
    })
    if response.status_code == 200:
        result = response.json()
        operator_name = result["assigned_operator"]["name"] if result["assigned_operator"] else "None"
        print(f"Client +987654321 (Telegram): {operator_name} - {result['distribution_reason']}")
        print(f"  Новый клиент: {result['is_new_client']}")
    
    # Повторное обращение от первого клиента (должно пойти тому же оператору)
    response = requests.post(f"{BASE_URL}/distribute/", json={
        "client_external_id": "+123456789",
        "source_id": source_ids[0],
        "message": "Follow up question"
    })
    if response.status_code == 200:
        result = response.json()
        operator_name = result["assigned_operator"]["name"] if result["assigned_operator"] else "None"
        print(f"Client +123456789 (повторное): {operator_name} - {result['distribution_reason']}")
        print(f"  Новый клиент: {result['is_new_client']}")
    
    # Повторное обращение от первого клиента с другого источника
    response = requests.post(f"{BASE_URL}/distribute/", json={
        "client_external_id": "+123456789",
        "source_id": source_ids[1],
        "message": "Contact from Web form"
    })
    if response.status_code == 200:
        result = response.json()
        operator_name = result["assigned_operator"]["name"] if result["assigned_operator"] else "None"
        print(f"Client +123456789 (Web): {operator_name} - {result['distribution_reason']}")
        print(f"  Новый клиент: {result['is_new_client']}")
    
    # 6. Показываем статистику системы
    print("\n=== СТАТИСТИКА СИСТЕМЫ ===")
    response = requests.get(f"{BASE_URL}/stats/system")
    if response.status_code == 200:
        stats = response.json()
        print(f"Всего клиентов: {stats['total_clients']}")
        print(f"Всего обращений: {stats['total_contacts']}")
        print(f"Всего операторов: {stats['total_operators']}")
        print(f"Активных операторов: {stats['active_operators']}")
        
        print("\nРаспределение по операторам:")
        for op_stat in stats['distribution_by_operators']:
            print(f"  {op_stat['operator_name']}:")
            print(f"    Активных клиентов: {op_stat['active_clients']}")
            print(f"    Всего обращений: {op_stat['total_contacts']}")
            print(f"    Обращения по источникам: {op_stat['contacts_by_source']}")
        
        print("\nПоследние клиенты:")
        for client_stat in stats['recent_clients'][:3]:
            print(f"  Клиент {client_stat['client']['external_id']} ({client_stat['client']['name']}):")
            print(f"    Всего обращений: {client_stat['total_contacts']}")
            print(f"    По источникам: {client_stat['contacts_by_source']}")
            print(f"    Оператор: {client_stat['assigned_operator']}")
    
    # 7. Показываем детальную информацию о клиенте
    print("\n=== ДЕТАЛИ КЛИЕНТА ===")
    # Находим ID клиента
    response = requests.get(f"{BASE_URL}/clients/by-external-id/+123456789")
    if response.status_code == 200:
        client = response.json()
        response = requests.get(f"{BASE_URL}/clients/{client['id']}/details")
        if response.status_code == 200:
            details = response.json()
            print(f"Клиент: {details['client']['external_id']} ({details['client']['name']})")
            print(f"Текущий оператор: {details['assigned_operator']['name'] if details['assigned_operator'] else 'None'}")
            print(f"Обращения ({len(details['contacts'])}):")
            for contact in details['contacts']:
                source_name = contact['source']['name']
                operator_name = contact['operator']['name'] if contact['operator'] else 'None'
                print(f"  - {contact['created_at']}: {source_name} -> {operator_name} ({contact['status']})")
                if contact['message']:
                    print(f"    Сообщение: {contact['message']}")
    
    # 8. Показываем статистику операторов
    print("\n=== СТАТИСТИКА ОПЕРАТОРОВ ===")
    response = requests.get(f"{BASE_URL}/stats/operators")
    if response.status_code == 200:
        op_stats = response.json()
        print(f"Всего операторов: {op_stats['total']}")
        print(f"Активных: {op_stats['active']}")
        for op in op_stats['operators']:
            print(f"  {op['operator_name']}: {op['active_clients']} активных клиентов, {op['total_contacts']} обращений")

if __name__ == "__main__":
    print("Запуск тестирования сервиса v2.0...")
    print("Убедитесь, что сервис запущен: python main.py")
    time.sleep(2)  # Даем время на запуск сервиса
    test_service_v2()
