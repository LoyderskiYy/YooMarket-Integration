import os
import json
import requests
from flask import Flask, render_template, jsonify, request
# Импорт токена из config.py
try:
    import config
    YOOMARKET_TOKEN = config.YOOMARKET_API_TOKEN
except ImportError:
    YOOMARKET_TOKEN = os.environ.get("YOOMARKET_API_TOKEN")
except AttributeError:
    YOOMARKET_TOKEN = os.environ.get("YOOMARKET_API_TOKEN")

# --- НАСТРОЙКИ API ---
API_TOKEN = YOOMARKET_TOKEN 
# Обновленный URL, основанный на предоставленной вами структуре
API_BASE_URL = "https://api.yoo.market/integration/v1" 
HEADERS = {}

if API_TOKEN:
    # Используем 'Bearer' токен, как указано в вашем коде
    HEADERS["Authorization"] = f"Bearer {API_TOKEN}"
    # Добавляем обязательный Content-Type
    HEADERS["Content-Type"] = "application/json"
else:
    print("!!! КРИТИЧЕСКАЯ ОШИБКА: Токен не найден в config.py или переменных окружения. API-запросы не будут работать. !!!")
    
app = Flask(__name__)

# --- Вспомогательная функция для API-запросов ---
def make_api_request(method, endpoint, data=None, params=None):
    """Оболочка для выполнения запросов к YooMarket API."""
    url = f"{API_BASE_URL}{endpoint}"
    print(f"-> Запрос: {method} {url}")
    
    try:
        if method == "GET":
            response = requests.get(url, headers=HEADERS, params=params)
        elif method == "POST":
            # Для POST-запросов используем json=data для автоматической сериализации
            response = requests.post(url, headers=HEADERS, json=data)
        else:
            return {"error": "Неверный метод HTTP"}, 400

        # Возвращаем JSON и HTTP-статус
        try:
            return response.json(), response.status_code
        except json.JSONDecodeError:
            # Иногда API возвращает 200 без тела (например, при активации/деактивации)
            return {"message": "Успешно, пустое тело ответа"}, response.status_code
    
    except requests.exceptions.RequestException as e:
        return {"error": "Ошибка соединения", "details": str(e)}, 500

# --- МАРШРУТЫ API ---

@app.route("/")
def index():
    """Главная страница, загружает фронтенд с Bootstrap."""
    return render_template("index.html")

@app.route("/api/status", methods=["GET"])
def check_status():
    """Проверяет валидность токена (GET /check)."""
    # Используем endpoint /check, как указано в вашем коде
    data, status_code = make_api_request("GET", "/check") 

    if status_code == 200:
        return jsonify({
            "status": "ok",
            "shop_title": data.get("shop", {}).get("title"),
            "integration_id": data.get("integration", {}).get("id")
        }), 200
    else:
        return jsonify({"status": "error", "message": "Ошибка авторизации или API"}), status_code

# --- МОДУЛЬ ЗАКАЗОВ ---

@app.route("/api/orders", methods=["GET"])
def get_orders():
    """Получает список заказов (GET /orders). Поддерживает фильтры и поиск через request.args."""
    data, status_code = make_api_request("GET", "/orders", params=request.args) 
    
    if status_code == 200:
        return jsonify({
            "orders": data.get("data", []),
            "meta": data.get("meta", {}), 
            "links": data.get("links", {}) 
        }), 200
    else:
        return jsonify({"error": "Ошибка получения списка заказов", "details": data}), status_code

@app.route("/api/orders/<int:order_id>/details", methods=["GET"])
def get_order_details(order_id):
    """Получает детальную информацию о конкретном заказе (GET /orders/{order_id})."""
    endpoint = f"/orders/{order_id}"
    data, status_code = make_api_request("GET", endpoint)

    if status_code == 200:
        return jsonify({"details": data}), 200
    else:
        return jsonify({"error": "Ошибка получения деталей заказа", "details": data}), status_code


@app.route("/api/orders/<int:order_id>/<action>", methods=["POST"])
def order_action(order_id, action):
    """Общий маршрут для действий над заказом: work, confirm, refund."""
    
    valid_actions = ["work", "confirm", "refund"]
    if action not in valid_actions:
        return jsonify({"error": "Неверное действие"}), 400
        
    endpoint = f"/orders/{order_id}/{action}"
    data, status_code = make_api_request("POST", endpoint)

    if status_code == 200:
        return jsonify({"status": "success", "message": f"Заказ {order_id}: {action} выполнено."}), 200
    elif status_code == 409:
        return jsonify({"status": "error", "message": "Невозможно выполнить действие. Неверный текущий статус."}), 409
    else:
        return jsonify({"status": "error", "message": "Ошибка выполнения действия", "details": data}), status_code

# --- МОДУЛЬ ОБЪЯВЛЕНИЙ ---

@app.route("/api/ads", methods=["GET"])
def get_ads():
    """Получает список объявлений (GET /ads)."""
    data, status_code = make_api_request("GET", "/ads")
    
    if status_code == 200:
        return jsonify({"ads": data.get("data", [])}), 200
    else:
        return jsonify({"error": "Ошибка получения списка объявлений", "details": data}), status_code

@app.route("/api/ads/<int:ad_id>/<action>", methods=["POST"])
def ad_action(ad_id, action):
    """Изменение статуса объявления (activate/deactivate)."""
    if action not in ["activate", "deactivate"]:
        return jsonify({"message": "Недопустимое действие"}), 400

    endpoint = f"/ads/{ad_id}/{action}"
    
    # Предполагаем, что API ожидает POST-запрос без тела
    data, status_code = make_api_request("POST", endpoint) 
    
    if status_code == 200:
        return jsonify({"status": "success", "message": f"Объявление {ad_id} успешно изменено на {action}."}), 200
    else:
        return jsonify({"status": "error", "message": "Ошибка изменения статуса объявления", "details": data}), status_code

@app.route("/api/ads/create", methods=["POST"])
def create_ad():
    """Создание нового объявления (POST /ads)."""
    try:
        data = request.json
        
        # Проверяем наличие обязательных полей
        required_fields = ["title", "description", "price_value", "price_currency", "category_id"]
        if not data or not all(key in data and data[key] for key in required_fields):
            return jsonify({"status": "error", "message": "Отсутствуют необходимые данные для создания объявления. Проверьте title, description, price_value, price_currency, category_id."}), 400

        # Формируем тело запроса для YooMarket API
        payload = {
            "title": data["title"],
            "description": data["description"],
            "price": {
                "value": float(data["price_value"]),
                "currency": data["price_currency"]
            },
            "category_id": int(data["category_id"])
        }
        
        # Используем endpoint /ads
        api_response, status_code = make_api_request("POST", "/ads", data=payload)
        
        # YooMarket API обычно возвращает 201 (Created) или 200
        if status_code in [201, 200]: 
            return jsonify({"status": "success", "message": "✅ Объявление успешно создано!", "details": api_response}), 200
        else:
            # Возвращаем ошибку API, если запрос был не 200/201
            return jsonify({"status": "error", "message": "❌ Ошибка API при создании объявления", "details": api_response}), status_code
    
    except ValueError:
        return jsonify({"status": "error", "message": "Неверный формат числа для цены или ID категории."}), 400
    except Exception as e:
        return jsonify({"status": "error", "message": "Внутренняя ошибка сервера", "details": str(e)}), 500


# --- МОДУЛЬ ЧАТОВ ---

@app.route("/api/chats/<int:chat_id>/messages", methods=["GET"])
def get_chat_messages(chat_id):
    """Получает сообщения чата (GET /chats/{chat_id}/messages)."""
    endpoint = f"/chats/{chat_id}/messages"
    data, status_code = make_api_request("GET", endpoint)

    if status_code == 200:
        return jsonify({"messages": data.get("data", [])}), 200
    else:
        return jsonify({"error": "Ошибка получения сообщений чата", "details": data}), status_code

@app.route("/api/chats/<int:chat_id>/send", methods=["POST"])
def send_chat_message(chat_id):
    """Отправляет сообщение в чат (POST /chats/{chat_id}/sendMessage)."""
    try:
        message_text = request.json['text']
    except:
        return jsonify({"error": "Не предоставлен текст сообщения"}), 400
        
    # Используем endpoint /chats/{chat_id}/sendMessage, как указано в вашем коде
    endpoint = f"/chats/{chat_id}/sendMessage"
    payload = {"text": message_text}

    data, status_code = make_api_request("POST", endpoint, data=payload)

    if status_code == 200:
        return jsonify({"status": "success", "message": "Сообщение отправлено."}), 200
    else:
        return jsonify({"status": "error", "message": "Не удалось отправить сообщение.", "details": data}), status_code


# --- ЗАПУСК ---
if __name__ == "__main__":
    app.run(debug=True)