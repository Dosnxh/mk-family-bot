"""Restaurant information and operator-confirmed demo table requests."""
import re
from datetime import date, timedelta
from bot import REST, TZ, norm, explicit_restaurant, parse, now_local, detect_language

def localize(text, lang):
    if lang != "kk":
        return text
    phrases = {
        "В каком заведении хотите столик?": "Қай мекемеде үстел брондағыңыз келеді?",
        "На сколько гостей нужен столик?": "Неше адамға үстел керек?",
        "На какую дату? Можно написать «сегодня», «завтра» или дату ГГГГ-ММ-ДД.": "Қай күнге? Бүгін, ертең немесе ЖЖЖЖ-АА-КК түрінде жазыңыз.",
        "К какому времени нужен столик? Например, 19:00.": "Қай уақытқа үстел керек? Мысалы, 19:00.",
        "Выберите адрес заведения.": "Мекенжайды таңдаңыз.",
        "Укажите номер адреса из списка.": "Тізімнен мекенжай нөмірін таңдаңыз.",
        "Эта дата уже прошла. На какую дату перенести?": "Бұл күн өтіп кетті. Қай күнге ауыстырамыз?",
        "Это время уже прошло. Укажите более позднее время.": "Бұл уақыт өтіп кетті. Кейінгі уақытты таңдаңыз.",
        "Заявка на столик": "Үстелге өтінім",
        "гостей:": "адам саны:",
        "Передать оператору на подтверждение?": "Растау үшін операторға жіберейік пе?",
    }
    for source, target in phrases.items():
        text = text.replace(source, target)
    return text

def info(topic, restaurant=None, lang=None):
    delivery = ("Доставка ежедневно 10:00–24:00. Бесплатно от 7 000 ₸ по городу "
                "и от 15 000 ₸ за городом. Ниже порога — от 600 ₸, точную цену подтвердит оператор.")
    if topic == "delivery":
        if lang == "kk":
            return ("Жеткізу күн сайын 10:00–24:00. Қала ішінде 7 000 ₸, қала сыртында "
                    "15 000 ₸ бастап тегін. Одан төмен сомаға 600 ₸ бастап. Нақты бағасын оператор растайды.")
        return delivery
    names = [restaurant] if restaurant in REST else list(REST)
    lines = []
    for name in names:
        r = REST[name]
        branches = " / ".join(f"{b['address']} ({b['opens']}–{b['closes']})" for b in r["branches"])
        lines.append(f"{name} — {r['cuisine']}. {branches}")
    return "\n".join(lines)

def booking(state, values, now, submit):
    b = state.setdefault("booking", {})
    state["stage"] = "booking"
    if values.get("restaurant") and b.get("restaurant") != values["restaurant"]:
        b.pop("branch", None)
    for key in ("restaurant", "people", "date", "time", "branch"):
        if values.get(key) is not None:
            b[key] = values[key]
    if b.get("restaurant") not in REST:
        return "В каком заведении хотите столик?\n" + "\n".join(REST)
    if type(b.get("people")) is not int or not 1 <= b["people"] <= 30:
        return "На сколько гостей нужен столик?"
    if not b.get("date"):
        return "На какую дату? Можно написать «сегодня», «завтра» или дату ГГГГ-ММ-ДД."
    try:
        day = date.fromisoformat(b["date"])
    except (TypeError, ValueError):
        b.pop("date", None)
        return "Укажите дату в формате ГГГГ-ММ-ДД."
    if day < now.date():
        b.pop("date", None)
        return "Эта дата уже прошла. На какую дату перенести?"
    tm = b.get("time")
    if not isinstance(tm, str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", tm):
        return "К какому времени нужен столик? Например, 19:00."
    hour, minute = map(int, tm.split(":"))
    if day == now.date() and (hour, minute) <= (now.hour, now.minute):
        b.pop("time", None)
        return "Это время уже прошло. Укажите более позднее время."
    branches = REST[b["restaurant"]]["branches"]
    if len(branches) > 1 and b.get("branch") not in range(1, len(branches) + 1):
        return "Выберите адрес заведения.\n" + "\n".join(f"{i}. {x['address']}" for i, x in enumerate(branches, 1))
    index = b.get("branch") if b.get("branch") is not None else 1
    if type(index) is not int or not 1 <= index <= len(branches):
        b.pop("branch", None)
        return "Укажите номер адреса из списка."
    branch = branches[index - 1]
    # Opening intervals may cross midnight.
    from bot import available
    from datetime import datetime
    target = datetime.combine(day, datetime.min.time(), TZ).replace(hour=hour, minute=minute)
    if not available(branch, target):
        b.pop("time", None)
        return f"Заведение работает {branch['opens']}–{branch['closes']}. Укажите время в эти часы."
    state["stage"] = "booking_confirm"
    return (f"Заявка на столик\n{b['restaurant']}, {branch['address']}\n"
            f"{day:%d.%m.%Y}, {tm}, гостей: {b['people']}. "
            "Передать оператору на подтверждение?")

def confirm_booking(state, submit, now):
    b = state.get("booking", {})
    if not b:
        state.clear()
        return "Начните новую заявку на столик."
    from datetime import datetime
    from bot import available
    try:
        day = date.fromisoformat(b["date"])
        h, m = map(int, b["time"].split(":"))
        target = datetime.combine(day, datetime.min.time(), TZ).replace(hour=h, minute=m)
        branch = REST[b["restaurant"]]["branches"][(b.get("branch") or 1) - 1]
        if target <= now or not available(branch, target):
            state["stage"] = "booking"
            b.pop("time", None)
            return "Укажите новое время для столика."
    except (KeyError, ValueError, IndexError, TypeError):
        state.clear()
        return "Не удалось проверить заявку. Начните бронирование заново."
    ref = None
    if submit:
        ref = submit({"type":"бронирование", "status":"ожидает подтверждения",
                      **{k:b.get(k) for k in ("restaurant","people","date","time","branch")}})
    lang = state.get("lang")
    state.clear()
    if lang == "kk":
        return ("Өтінім операторға жіберілді. Үстел мекеме растағаннан кейін брондалады."
                + (f" Өтінім коды: {ref}." if isinstance(ref, str) else ""))
    return ("Заявка передана оператору. Столик будет забронирован после подтверждения заведения."
            + (f" Код заявки: {ref}. Сохраните его для проверки статуса." if isinstance(ref, str) else ""))

def rule_values(message, now):
    t = norm(message)
    values = {}
    named = explicit_restaurant(t)
    if named:
        values["restaurant"] = named
    p = parse(message)
    if "people" in p:
        values["people"] = p["people"]
    if "time" in p:
        values["time"] = "%02d:%02d" % p["time"]
    if "послезавтра" in t:
        values["date"] = (now.date() + timedelta(days=2)).isoformat()
    elif "завтра" in t or "ертен" in t:
        values["date"] = (now.date() + timedelta(days=1)).isoformat()
    elif "сегодня" in t or "бугин" in t:
        values["date"] = now.date().isoformat()
    else:
        m = re.search(r"\b\d{4}-\d{2}-\d{2}\b", t)
        if m:
            values["date"] = m[0]
    m = re.fullmatch(r"(?:адрес\s*)?([12])", t)
    if m:
        values["branch"] = int(m[1])
    return values

def fallback(message, state, now, submit, lang_override=None):
    t = norm(message)
    lang = lang_override or ("kk" if re.search(r"устел|бронда", t) else detect_language(message, state.get("lang")))
    if t in ("отмена", "отменить", "старт", "заново"):
        return None
    if state.get("stage") == "booking_confirm":
        if t in ("да", "подтверждаю", "ок", "иa", "иа"):
            return confirm_booking(state, submit, now)
        if t in ("нет", "жок"):
            state.clear()
            return "Заявка отменена."
        return "Подтвердите заявку словом «да» или отмените её."
    if state.get("stage") == "booking" or re.search(r"брони|заброни|столик|стол на|устел", t):
        if state.get("stage") not in ("booking", "booking_confirm"):
            state.clear()
        state["lang"] = lang
        return localize(booking(state, rule_values(message, now), now, submit), lang)
    if "часы работы" in t or "адрес ресторан" in t or "где находится" in t:
        return info("hours", explicit_restaurant(t))
    if "стоимость доставки" in t or "бесплатная доставка" in t:
        return info("delivery")
    if "жеткизу" in t and any(w in t for w in ("канша", "шарт", "багасы", "тегин")):
        return info("delivery", lang=lang_override or "kk")
    if "мекенжай" in t or "жумыс уакыты" in t:
        return info("hours", explicit_restaurant(t), lang_override or "kk")
    return None
