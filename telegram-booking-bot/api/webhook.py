# api/webhook.py
# Главный файл для обработки webhook от Telegram

import os
import json
import asyncio
from datetime import datetime, timedelta
from typing import Optional, Dict, Any

import aiohttp
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import Update
from aiogram.enums import ParseMode

# Конфигурация из переменных окружения
TELEGRAM_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', '8549741975:AAG9MrkehgPdwOQtMaQUCWHtwELg-2DObf4')
BITRIX_WEBHOOK = os.getenv('BITRIX_WEBHOOK_URL', 'https://b24-wtr3dd.bitrix24.ru/rest/1/lc8qq82lhb8szz87')
WEBHOOK_URL = os.getenv('WEBHOOK_URL', '')

# Коды полей Битрикс24 (из вашей конфигурации)
BITRIX_FIELDS = {
    'checkin_date': 'UF_CRM_1767780547',
    'checkout_date': 'UF_CRM_1767780610',
    'property_name': 'UF_CRM_1767780670',
    'prepayment_amount': 'UF_CRM_1767780723',
    'telegram_id': 'UF_CRM_1767780474',  # Telegram ID в контактах
}

# Инициализация бота
bot = Bot(token=TELEGRAM_TOKEN, parse_mode=ParseMode.HTML)
dp = Dispatcher()

# Шаблоны сообщений
MESSAGE_TEMPLATES = {
    'greeting': """
👋 Здравствуйте, {name}!

Спасибо за вашу заявку на бронирование с {checkin} по {checkout}.
Мы рады приветствовать вас!

Наш менеджер свяжется с вами в ближайшее время для уточнения деталей.
""",
    
    'prepayment_request': """
💳 Уважаемый(-ая) {name}!

Для подтверждения бронирования необходимо внести предоплату в размере {amount} руб.

Реквизиты для оплаты:
[Добавьте сюда ваши реквизиты]

После оплаты, пожалуйста, отправьте чек в этот чат.
""",
    
    'booking_confirmed': """
✅ Отлично! Ваше бронирование подтверждено!

📅 Дата заезда: {checkin}
📅 Дата выезда: {checkout}
🏠 Объект: {property_name}

Ждём вас с нетерпением!
""",
    
    'reminder_3days': """
⏰ Напоминание!

Через 3 дня - {checkin} - ваш заезд!

Если у вас есть вопросы или пожелания, сообщите нам заранее.
Контакт для связи: {contact_phone}
""",
    
    'contract_request': """
📄 Добрый день, {name}!

Завтра ваш заезд. Пожалуйста, ознакомьтесь с договором и подпишите его.

Для подписания перейдите по ссылке: [Добавьте ссылку на договор]
""",
    
    'checkin_instructions': """
🏡 Инструкция по заезду

Адрес: {address}

🔑 Как получить ключи:
[Добавьте инструкцию по получению ключей]

📞 Контакт хозяина: {host_phone}
🕐 Время заезда: с 14:00

Приятного отдыха!
""",
    
    'welcome_checkin': """
🎉 Добро пожаловать!

Надеемся, что заезд прошёл комфортно.

Если возникнут вопросы или понадобится помощь - пишите в этот чат или звоните {support_phone}

Хорошего отдыха! 🌟
""",
    
    'checkout_message': """
👋 До свидания!

Спасибо, что выбрали нас! Надеемся, вам понравилось.

Будем рады видеть вас снова! ❤️
""",
    
    'review_request': """
⭐️ Оставьте отзыв!

{name}, нам очень важно ваше мнение.

Пожалуйста, оставьте отзыв о проживании на одной из платформ:
- Яндекс: [ссылка]
- Google: [ссылка]
- Или просто напишите здесь в чат

За отзыв - приятный бонус при следующем бронировании! 🎁
"""
}

# ===== Bitrix24 API =====

class BitrixAPI:
    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url.rstrip('/')
    
    async def call_method(self, method: str, params: Dict[str, Any] = None) -> Dict:
        """Вызов метода Bitrix24 API"""
        url = f"{self.webhook_url}/{method}.json"
        async with aiohttp.ClientSession() as session:
            try:
                async with session.post(url, json=params or {}) as response:
                    result = await response.json()
                    return result
            except Exception as e:
                print(f"Bitrix API Error: {e}")
                return {}
    
    async def get_deal(self, deal_id: int) -> Optional[Dict]:
        """Получить данные сделки"""
        result = await self.call_method('crm.deal.get', {'id': deal_id})
        return result.get('result')
    
    async def get_contact(self, contact_id: int) -> Optional[Dict]:
        """Получить данные контакта"""
        result = await self.call_method('crm.contact.get', {'id': contact_id})
        return result.get('result')
    
    async def update_deal(self, deal_id: int, fields: Dict) -> bool:
        """Обновить сделку"""
        result = await self.call_method('crm.deal.update', {
            'id': deal_id,
            'fields': fields
        })
        return result.get('result', False)
    
    async def update_contact(self, contact_id: int, fields: Dict) -> bool:
        """Обновить контакт"""
        result = await self.call_method('crm.contact.update', {
            'id': contact_id,
            'fields': fields
        })
        return result.get('result', False)

bitrix = BitrixAPI(BITRIX_WEBHOOK)

# ===== Обработчики команд бота =====

@dp.message(Command('start'))
async def cmd_start(message: types.Message):
    """Команда /start"""
    telegram_id = message.from_user.id
    username = message.from_user.username
    full_name = message.from_user.full_name
    
    await message.answer(
        f"👋 Здравствуйте, {full_name}!\n\n"
        f"Я бот для управления бронированиями.\n\n"
        f"Ваш Telegram ID: <code>{telegram_id}</code>\n\n"
        f"<b>Важно:</b> Сообщите этот ID менеджеру для связи вашего профиля с бронированием.\n\n"
        f"📱 Используйте /help для списка команд"
    )

@dp.message(Command('help'))
async def cmd_help(message: types.Message):
    """Команда /help"""
    await message.answer(
        "📌 <b>Доступные команды:</b>\n\n"
        "/start - Начало работы и получение Telegram ID\n"
        "/help - Эта справка\n"
        "/contact - Связаться с поддержкой\n\n"
        "💬 Просто пишите сообщения - мы ответим!"
    )

@dp.message(Command('contact'))
async def cmd_contact(message: types.Message):
    """Контакты поддержки"""
    support_phone = os.getenv('SUPPORT_PHONE', '+7 (999) 123-45-67')
    await message.answer(
        f"📞 <b>Контакты поддержки:</b>\n\n"
        f"Телефон: {support_phone}\n\n"
        f"Или просто напишите ваш вопрос здесь!"
    )

@dp.message()
async def handle_message(message: types.Message):
    """Обработка всех текстовых сообщений"""
    await message.answer(
        "📩 Спасибо за сообщение!\n"
        "Наш менеджер ответит вам в ближайшее время."
    )

# ===== Функции отправки сообщений =====

async def send_template_message(
    telegram_id: int,
    template_key: str,
    **kwargs
) -> bool:
    """Отправить сообщение по шаблону"""
    try:
        template = MESSAGE_TEMPLATES.get(template_key)
        if not template:
            return False
        
        message_text = template.format(**kwargs)
        await bot.send_message(telegram_id, message_text)
        return True
    except Exception as e:
        print(f"Error sending message to {telegram_id}: {e}")
        return False

def format_date(date_str: str) -> str:
    """Форматирование даты из Битрикс"""
    try:
        if not date_str:
            return "не указана"
        # Битрикс возвращает дату в формате ISO
        dt = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
        return dt.strftime('%d.%m.%Y %H:%M')
    except:
        return date_str

# ===== Обработка событий от Битрикс =====

async def handle_bitrix_event(event_data: Dict) -> Dict:
    """Обработка webhook от Битрикс24"""
    try:
        event = event_data.get('event')
        print(f"Received Bitrix event: {event}")
        
        if event == 'ONCRMDEALADD':
            # Новая сделка создана
            deal_id = event_data.get('data', {}).get('FIELDS', {}).get('ID')
            if deal_id:
                await handle_new_deal(int(deal_id))
        
        elif event == 'ONCRMDEALUPDATE':
            # Сделка обновлена
            deal_id = event_data.get('data', {}).get('FIELDS', {}).get('ID')
            if deal_id:
                await handle_deal_update(int(deal_id))
        
        return {"status": "ok"}
    except Exception as e:
        print(f"Error handling Bitrix event: {e}")
        return {"status": "error", "message": str(e)}

async def handle_new_deal(deal_id: int):
    """Обработка новой сделки - отправка приветствия"""
    try:
        print(f"Handling new deal: {deal_id}")
        
        deal = await bitrix.get_deal(deal_id)
        if not deal:
            print(f"Deal {deal_id} not found")
            return
        
        contact_id = deal.get('CONTACT_ID')
        if not contact_id:
            print(f"No contact for deal {deal_id}")
            return
        
        contact = await bitrix.get_contact(int(contact_id))
        if not contact:
            print(f"Contact {contact_id} not found")
            return
        
        # Получаем Telegram ID из контакта
        telegram_id = contact.get(BITRIX_FIELDS['telegram_id'])
        
        if not telegram_id:
            print(f"No Telegram ID for contact {contact_id}")
            return
        
        # Получаем даты из сделки
        checkin = format_date(deal.get(BITRIX_FIELDS['checkin_date'], ''))
        checkout = format_date(deal.get(BITRIX_FIELDS['checkout_date'], ''))
        
        print(f"Sending greeting to {telegram_id}")
        
        await send_template_message(
            int(telegram_id),
            'greeting',
            name=contact.get('NAME', 'Гость'),
            checkin=checkin,
            checkout=checkout
        )
        
        print(f"Greeting sent successfully to {telegram_id}")
        
    except Exception as e:
        print(f"Error in handle_new_deal: {e}")

async def handle_deal_update(deal_id: int):
    """Обработка обновления сделки"""
    try:
        print(f"Handling deal update: {deal_id}")
        
        deal = await bitrix.get_deal(deal_id)
        if not deal:
            return
        
        contact_id = deal.get('CONTACT_ID')
        if not contact_id:
            return
        
        contact = await bitrix.get_contact(int(contact_id))
        if not contact:
            return
        
        telegram_id = contact.get(BITRIX_FIELDS['telegram_id'])
        if not telegram_id:
            return
        
        # Получаем данные для отправки
        property_name = deal.get(BITRIX_FIELDS['property_name'], 'Объект')
        checkin = format_date(deal.get(BITRIX_FIELDS['checkin_date'], ''))
        checkout = format_date(deal.get(BITRIX_FIELDS['checkout_date'], ''))
        
        # Можно добавить логику проверки статуса и отправки соответствующих сообщений
        # Например, если изменилась стадия сделки, отправляем подтверждение
        
        print(f"Deal {deal_id} updated, telegram_id: {telegram_id}")
        
    except Exception as e:
        print(f"Error in handle_deal_update: {e}")

# ===== Vercel Handler =====

from http.server import BaseHTTPRequestHandler

class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        """Обработка POST запросов"""
        content_length = int(self.headers.get('Content-Length', 0))
        post_data = self.rfile.read(content_length)
        
        try:
            data = json.loads(post_data.decode('utf-8'))
            
            # Определяем тип webhook
            if 'event' in data:
                # Webhook от Битрикс24
                print(f"Received Bitrix webhook: {data.get('event')}")
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                result = loop.run_until_complete(handle_bitrix_event(data))
                
                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps(result).encode())
            else:
                # Webhook от Telegram
                print(f"Received Telegram update")
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                
                update = Update(**data)
                loop.run_until_complete(dp.feed_update(bot, update))
                
                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"ok": true}')
        
        except Exception as e:
            print(f"Error handling request: {e}")
            import traceback
            traceback.print_exc()
            self.send_response(500)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"error": str(e)}).encode())
    
    def do_GET(self):
        """Обработка GET запросов (для проверки работоспособности)"""
        self.send_response(200)
        self.send_header('Content-type', 'text/html; charset=utf-8')
        self.end_headers()
        response = """
        <html>
        <head><meta charset="utf-8"><title>Booking Bot</title></head>
        <body>
            <h1>🤖 Бот для бронирований работает!</h1>
            <p>Webhook готов принимать запросы от Telegram и Битрикс24</p>
        </body>
        </html>
        """
        self.wfile.write(response.encode('utf-8'))
