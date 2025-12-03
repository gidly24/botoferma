# books_discussion_orchestrator.py
import asyncio
import logging
import random
import re
from typing import List
from telethon import TelegramClient, events

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("books_orch")

# === Укажите свои данные ===
api_id_1 = 31579070        # ваш api_id
api_hash_1 = "6c6caa5158605f63d7e7fc6b1066311b"
bot_token_1 = "8599629156:AAHkWBgInDYLIoGGQzC3LfD9YLhjbqlDcDQ"
session_name_1 = "session_bot_1"

api_id_2 = 31579070        # ваш api_id
api_hash_2 = "6c6caa5158605f63d7e7fc6b1066311b"
bot_token_2 = "8318447749:AAFIo_oZAGG8ax1JKQCnBIH2bwMb1aQVVII"
session_name_2 = "session_bot_2"
# ===========================

client1 = TelegramClient(session_name_1, api_id_1, api_hash_1)
client2 = TelegramClient(session_name_2, api_id_2, api_hash_2)

# Настройки обсуждения
DEFAULT_ROUNDS = 4            # число реплик на каждую сторону (в сумме 2*rounds сообщений)
DELAY_BETWEEN_MESSAGES = 2.0  # секунды между сообщениями (уменьшите/увеличьте)
MAX_CONCURRENT_CHAT = 1       # сколько обсуждений одновременно можно вести в одном чате (защита)

# Простейшая база книг и шаблонов реплик
BOOKS = [
    {"title": "Мастер и Маргарита", "author": "М. Булгаков"},
    {"title": "Преступление и наказание", "author": "Ф. Достоевский"},
    {"title": "1984", "author": "Дж. Оруэлл"},
    {"title": "Война и мир", "author": "Л. Толстой"},
    {"title": "Над пропастью во ржи", "author": "Дж. Д. Сэлинджер"},
]

BOT1_OPINIONS = [
    "Мне кажется, что '{}' — выдающееся произведение, потому что {}.",
    "Я бы рекомендовал прочитать '{}' тем, кто ценит {}.",
    "'{}' оставил у меня глубокое впечатление: {}.",
]

BOT2_COUNTERS = [
    "Интересная точка зрения. Но у меня другое мнение: '{}' важен также из-за {}.",
    "Согласен отчасти, но '{}' сложно рекомендовать всем — {}.",
    "А вот я думаю иначе: '{}' замечателен тем, что {}.",
]

BOT2_ADDITIONAL = [
    "Кстати, у автора есть и другие достойные вещи.",
    "Также интересно обсудить стиль и психологии персонажей.",
    "Если хотите похожее, могу предложить похожие книги."
]

# Контроль активных обсуждений
active_discussions = {}  # chat_id -> True

def normalize_text(text: str) -> str:
    if not text:
        return ""
    s = text.lower()
    s = re.sub(r'\s+', ' ', s).strip()
    return s

async def send_and_log(sender_name: str, client: TelegramClient, chat_id: int, text: str):
    try:
        logger.info("[%s] отправка в chat_id=%s: %s", sender_name, chat_id, text)
        await client.send_message(chat_id, text)
        logger.info("[%s] отправлено", sender_name)
    except Exception as e:
        logger.exception("Ошибка при отправке от %s: %s", sender_name, e)

def pick_book() -> dict:
    return random.choice(BOOKS)

def gen_bot1_text(book: dict) -> str:
    template = random.choice(BOT1_OPINIONS)
    # простая доп. причина
    reason = random.choice([
        "глубокий сюжет",
        "философская идея",
        "яркие персонажи",
        "необычная структура",
        "насыщенный язык"
    ])
    return template.format(book["title"], reason)

def gen_bot2_text(book: dict) -> str:
    template = random.choice(BOT2_COUNTERS)
    reason = random.choice([
        "исторический контекст",
        "сложность языка",
        "моральная неоднозначность",
        "политическая сатира",
        "психологическая глубина"
    ])
    return template.format(book["title"], reason)

async def orchestrate_discussion(chat_id: int, rounds: int = DEFAULT_ROUNDS):
    if active_discussions.get(chat_id):
        logger.info("В чате %s уже идёт обсуждение — игнорирую повторный запуск", chat_id)
        return

    active_discussions[chat_id] = True
    try:
        book = pick_book()
        header = f"Начинаем обсуждение книги: «{book['title']}» — {book['author']}\n(реплики отправляют два бота)"
        await send_and_log("orchestrator", client1, chat_id, header)
        await asyncio.sleep(1.0)

        for i in range(rounds):
            # Bot1 высказывается
            bot1_msg = gen_bot1_text(book)
            await send_and_log("bot1", client1, chat_id, bot1_msg)
            await asyncio.sleep(DELAY_BETWEEN_MESSAGES)

            # Bot2 отвечает
            bot2_msg = gen_bot2_text(book)
            # иногда добавим дополнительную фразу
            if random.random() < 0.4:
                bot2_msg = f"{bot2_msg} {random.choice(BOT2_ADDITIONAL)}"
            await send_and_log("bot2", client2, chat_id, bot2_msg)
            await asyncio.sleep(DELAY_BETWEEN_MESSAGES + 0.5)

        footer = "Обсуждение завершено. Если хотите — запустите снова `/discuss_books`."
        await send_and_log("orchestrator", client1, chat_id, footer)
    finally:
        active_discussions.pop(chat_id, None)

# Обработчики команд — триггер для обсуждения
@client1.on(events.NewMessage(pattern=r'^/discuss_books(?:\s+(\d+))?$', outgoing=False))
async def handler_start_discuss_client1(event):
    sender = await event.get_sender()
    if getattr(sender, "bot", False):
        return  # игнорируем ботов
    rounds_text = event.pattern_match.group(1)
    rounds = int(rounds_text) if rounds_text and rounds_text.isdigit() else DEFAULT_ROUNDS
    chat_id = event.chat_id
    logger.info("Команда /discuss_books от %s в chat_id=%s, rounds=%s", getattr(sender, "username", None), chat_id, rounds)
    # немедленно ответим в чат и запустим фоновой задачей
    await event.reply(f"Запускаю обсуждение ({rounds} раундов). Подождите...")
    # запускаем оркестратор в фоне (не блокируем обработчик)
    asyncio.create_task(orchestrate_discussion(chat_id, rounds))

@client2.on(events.NewMessage(pattern=r'^/discuss_books(?:\s+(\d+))?$', outgoing=False))
async def handler_start_discuss_client2(event):
    # тот же обработчик для второго бота
    sender = await event.get_sender()
    if getattr(sender, "bot", False):
        return
    rounds_text = event.pattern_match.group(1)
    rounds = int(rounds_text) if rounds_text and rounds_text.isdigit() else DEFAULT_ROUNDS
    chat_id = event.chat_id
    logger.info("Команда /discuss_books от %s в chat_id=%s, rounds=%s", getattr(sender, "username", None), chat_id, rounds)
    await event.reply(f"Запускаю обсуждение ({rounds} раундов). Подождите...")
    asyncio.create_task(orchestrate_discussion(chat_id, rounds))

# Команда для локального теста: запустить обсуждение прямо (вручную)
async def trigger_local_test(chat_id):
    await orchestrate_discussion(chat_id, rounds=3)

# Старт и информация
async def print_info(client, label):
    me = await client.get_me()
    logger.info("%s: запущен как %s (id=%s, username=%s, bot=%s)",
                label, getattr(me, 'first_name', None),
                getattr(me, 'id', None),
                getattr(me, 'username', None),
                getattr(me, 'bot', None))

async def main():
    # стартуем оба клиента
    await client1.start(bot_token=bot_token_1)
    await client2.start(bot_token=bot_token_2)

    await print_info(client1, "Client1")
    await print_info(client2, "Client2")

    logger.info("Оба бота запущены. Ожидаю команду /discuss_books в группе...")
    await asyncio.gather(
        client1.run_until_disconnected(),
        client2.run_until_disconnected()
    )

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Остановлено вручную")
