import asyncio
import os
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from dotenv import load_dotenv
from texts import texts
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
import sqlite3
from utils import create_tables, create_keyboard, create_events_keyboard, check_admin

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
bot = Bot(token=TOKEN)
dp = Dispatcher()
data = sqlite3.connect("event.db")
cur = data.cursor()
def get_menu(user_id: int, lang):
    if check_admin(user_id, cur):
        return (
    texts[lang]["admin_menu"]
)
    return (
    texts[lang]["menu"]
)


async def main():
    print("Бот работает!")
    await dp.start_polling(bot)


class AddEvent(StatesGroup):
    name = State()
    day = State()
    month = State()
    time = State()
    cpeople = State()
    place = State()
class Password(StatesGroup):
    password = State()
class Sign_up(StatesGroup):
    username = State()
    placename = State()
class Edit(StatesGroup):
    name = State()
    time = State()
    month = State()
    day = State()
class Regs(StatesGroup):
    name = State()


# Remember the language for each Telegram user.
# 保存每个 Telegram 用户选择的语言。
data.execute("create table if not exists languages (user_id integer primary key, lang text not null)")


async def get_language(event):
    row = data.execute("select lang from languages where user_id = ?", (event.from_user.id,)).fetchone()
    return {"lang": row[0] if row else None}


dp.message.filter(get_language)
dp.callback_query.filter(get_language)

language_question = ("На каком языке хотите общаться?\n"
                     "Which language would you like to use?\n"
                     "您想使用哪种语言？\n\nРусский / English / 中文")


@dp.message(Command("start"))
async def cmd_start(message: Message, state):
    await state.clear()
    with data:
        data.execute("delete from languages where user_id = ?", (message.from_user.id,))
    await message.answer(language_question)


@dp.message(lambda message, lang: lang is None)
async def choose_language(message: Message, state):
    answer = (message.text or "").strip().lower()
    if answer in ["русский", "russian", "俄语", "ru"]:
        lang = "ru"
    elif answer in ["английский", "english", "英语", "en"]:
        lang = "en"
    elif answer in ["китайский", "chinese", "中文", "汉语", "zh"]:
        lang = "zh"
    else:
        await message.answer(language_question)
        return
    with data:
        data.execute("insert or replace into languages (user_id, lang) values (?, ?)",
                     (message.from_user.id, lang))
    await show_menu(message, lang)


@dp.callback_query(lambda callback, lang: lang is None)
async def request_language(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer(language_question)


async def show_menu(message: Message, lang):
    print("старт")
    create_tables(data)
    await message.answer(texts[lang]["welcome"].format(get_menu(message.from_user.id, lang)))


@dp.message(Command("events"))
async def cmd_events(message: Message, lang):
    cur.execute("select name, month, day, time, cpeople, place from events order by cast(month as int), cast(day as int), cast(time as int)")
    ev = cur.fetchall()
    if ev == []:
        await message.answer(texts[lang]["empty"])
        return
    mes = texts[lang]["events"]
    for i in ev:
        mes += (
            texts[lang]["details"].format(i[0], str(i[2]).zfill(2), str(i[1]).zfill(2), str(i[3]).zfill(2), i[4], i[5])
        )
    await message.answer(mes)


@dp.message(Command("add"))
async def cmd_add(message: Message, state: FSMContext, lang):
    if not check_admin(message.from_user.id, cur):
        await message.answer(texts[lang]["admin_only"])
        return
    await message.answer(texts[lang]["name"])
    await state.set_state(AddEvent.name)


@dp.message(AddEvent.name)
async def add_name(message: Message, state: FSMContext, lang):
    await state.update_data(name=message.text)
    await message.answer(texts[lang]["hour"], reply_markup=create_keyboard(24, "hour"))
    await state.set_state(AddEvent.day)


@dp.callback_query(F.data.startswith("hour_"))
async def cb_register(callback: CallbackQuery, state: FSMContext, lang):
    hour = int(callback.data.split("_")[1])
    await state.update_data(time=hour)
    await state.set_state(AddEvent.month)
    await callback.message.answer(texts[lang]["month"], reply_markup=create_keyboard(12, "month"))
    await callback.answer()


@dp.callback_query(F.data.startswith("month_"))
async def cb_register(callback: CallbackQuery, state: FSMContext, lang):
    month = int(callback.data.split("_")[1])
    await state.update_data(month=month)
    await state.set_state(AddEvent.day)
    if month in [1, 3, 5, 7, 8, 10, 12]:
        keyboard = create_keyboard(31, "day")
    elif month == 2:
        keyboard = create_keyboard(28, "day")
    else:
        keyboard = create_keyboard(30, "day")
    await callback.message.answer(texts[lang]["day"], reply_markup=keyboard)
    await callback.answer()


@dp.callback_query(F.data.startswith("day_"))
async def cb_register(callback: CallbackQuery, state: FSMContext, lang):
    day = int(callback.data.split("_")[1])
    await state.update_data(day=day)
    await state.set_state(AddEvent.cpeople)
    await callback.message.answer(texts[lang]["people"])
    await callback.answer()


@dp.message(AddEvent.cpeople)
async def add_name(message: Message, state: FSMContext, lang):
    await state.update_data(cpeople=message.text)
    await state.set_state(AddEvent.place)
    await message.answer(texts[lang]["venue"])


@dp.message(AddEvent.place)
async def add_name(message: Message, state: FSMContext, lang):
    await state.update_data(place=message.text)
    event = await state.get_data()
    print(event)
    data.execute("""insert into events (name,month,day,time,cpeople,place) values (?,?,?,?,?,?) """,
                 [event["name"], event["month"], event["day"], event["time"], event["cpeople"], event["place"]])
    data.commit()
    await state.clear()
    await message.answer(texts[lang]["added"])


@dp.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext, lang):
    if check_admin(message.from_user.id, cur):
        await message.answer(texts[lang]["already_admin"].format(get_menu(message.from_user.id, lang)))
        return
    await message.answer(texts[lang]["password"])
    await state.set_state(Password.password)


@dp.message(Password.password)
async def check_password(message: Message, state: FSMContext, lang):
    user_id = message.from_user.id
    try:
        us_password = int(message.text)
    except (ValueError, TypeError):
        await message.answer(texts[lang]["wrong_password"])
        return
    if us_password == int(os.environ["ADMIN_PASSWORD"]):
        cur.execute(f"""select user_id from admin where user_id = ? """, [user_id,])
        usid = cur.fetchone()
        if usid is None:
            data.execute("insert into admin (user_id) values (?)", (user_id,))
            data.commit()
            await message.answer(texts[lang]["admin_granted"].format(get_menu(message.from_user.id, lang)))
        else:
            await message.answer(texts[lang]["already_admin"].format(get_menu(message.from_user.id, lang)))
        await state.clear()
    else:
        await message.answer(texts[lang]["wrong_password"])


@dp.message(Command("sign_up"))
async def cmd_sign_up(message: Message, state: FSMContext, lang):
    keyboard = create_events_keyboard("signevent", cur)
    if keyboard is None:
        await message.answer(texts[lang]["empty"])
        return
    await message.answer(texts[lang]["choose"], reply_markup=keyboard)
    await state.set_state(Sign_up.placename)


@dp.callback_query(Sign_up.placename, F.data.startswith("signevent_"))
async def Sign_up_placename(callback: CallbackQuery, state: FSMContext, lang):
    evid = int(callback.data.split("_")[1])
    cur.execute("select name from events where id = ?", (evid,))
    x = cur.fetchone()
    if x is None:
        await callback.message.answer(texts[lang]["missing"])
        await state.clear()
        await callback.answer()
        return
    await state.update_data(name=x[0])
    await state.set_state(Sign_up.username)
    await callback.message.answer(texts[lang]["your_name"])
    await callback.answer()


@dp.message(Sign_up.username)
async def cmd_sign_up(message: Message, state: FSMContext, lang):
    user_id = message.from_user.id
    await state.update_data(username=message.text)
    register = await state.get_data()
    cur.execute("select eventname from register where user_id = ? and eventname = ?", (user_id, register["name"]))
    x = cur.fetchone()
    print(x)
    if x is None:
        cur.execute("""insert into register(user_id, username, eventname)values(?, ?, ?) """, [user_id, register["username"], register["name"]])
        data.commit()
        await message.answer(texts[lang]["registered"])
    else:
        await message.answer(texts[lang]["duplicate"])
    await state.clear()


@dp.message(Command("edit"))
async def cmd_edit(message: Message, state: FSMContext, lang):
    if not check_admin(message.from_user.id, cur):
        await message.answer(texts[lang]["admin_only"])
        return
    keyboard = create_events_keyboard("editevent", cur)
    if keyboard is None:
        await message.answer(texts[lang]["empty"])
        return
    await message.answer(texts[lang]["choose"], reply_markup=keyboard)
    await state.set_state(Edit.name)


@dp.callback_query(Edit.name, F.data.startswith("editevent_"))
async def Edit_name(callback: CallbackQuery, state: FSMContext, lang):
    evid = int(callback.data.split("_")[1])
    cur.execute("select id from events where id = ?", (evid,))
    x = cur.fetchone()
    if x is None:
        await callback.message.answer(texts[lang]["missing"])
        await state.clear()
        await callback.answer()
        return
    await state.update_data(event_id=evid)
    await state.set_state(Edit.time)
    await callback.message.answer(texts[lang]["new_hour"], reply_markup=create_keyboard(24, "edit_hour"))
    await callback.answer()


@dp.callback_query(F.data.startswith("edit_hour_"))
async def edit_hour(callback: CallbackQuery, state: FSMContext, lang):
    hour = int(callback.data.split("_")[2])
    await state.update_data(time=hour)
    await callback.message.answer(texts[lang]["new_month"], reply_markup=create_keyboard(12, "edit_month"))
    await state.set_state(Edit.month)
    await callback.answer()

@dp.callback_query(F.data.startswith("edit_month_"))
async def edit_month(callback: CallbackQuery, state: FSMContext, lang):
    month = int(callback.data.split("_")[2])
    await state.update_data(month=month)
    if month in [1, 3, 5, 7, 8, 10, 12]:
        keyboard = create_keyboard(31, "edit_day")
    elif month == 2:
        keyboard = create_keyboard(28, "edit_day")
    else:
        keyboard = create_keyboard(30, "edit_day")
    await callback.message.answer(texts[lang]["new_day"], reply_markup=keyboard)
    await state.set_state(Edit.day)
    await callback.answer()

@dp.callback_query(F.data.startswith("edit_day_"))
async def edit_day(callback: CallbackQuery, state: FSMContext, lang):
    day = int(callback.data.split("_")[2])
    await state.update_data(day=day)
    event = await state.get_data()
    cur.execute(
        "update events set time = ?, month = ?, day = ? where id = ?",
        (event["time"], event["month"], event["day"], event["event_id"])
    )
    data.commit()
    await callback.message.answer(texts[lang]["updated"])
    await state.clear()
    await callback.answer()


@dp.message(Command("regs"))
async def cmd_regs(message: Message, state: FSMContext, lang):
    if not check_admin(message.from_user.id, cur):
        await message.answer(texts[lang]["admin_only"])
        return
    keyboard = create_events_keyboard("regevent", cur)
    if keyboard is None:
        await message.answer(texts[lang]["empty"])
        return
    await message.answer(texts[lang]["choose"], reply_markup=keyboard)
    await state.set_state(Regs.name)


@dp.callback_query(Regs.name, F.data.startswith("regevent_"))
async def Regs_name(callback: CallbackQuery, state: FSMContext, lang):
    evid = int(callback.data.split("_")[1])
    cur.execute("select name from events where id = ?", (evid,))
    x = cur.fetchone()
    if x is None:
        await callback.message.answer(texts[lang]["missing"])
        await state.clear()
        await callback.answer()
        return
    cur.execute("select username from register where eventname = ?", (x[0],))
    reg = cur.fetchall()
    if reg == []:
        await callback.message.answer(texts[lang]["no_regs"].format(x[0]))
        await callback.answer()
        return
    mes = texts[lang]["registrations"].format(x[0], len(reg))
    for n, i in enumerate(reg, 1):
        mes += f"{n}. {i[0]}\n"
    await callback.message.answer(mes)
    await callback.answer()

asyncio.run(main())
