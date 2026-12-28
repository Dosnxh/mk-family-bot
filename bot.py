"""MK Family demo assistant. All prices and names come from menu.json."""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

DATA = json.loads(Path(__file__).with_name("menu.json").read_text(encoding="utf-8"))
MENU = DATA["menu"]
REST = {r["name"]: r for r in DATA["restaurants"]}
BY_ID = {m["id"]: m for m in MENU}
TZ = timezone(timedelta(hours=5))

def norm(s):
    return s.lower().replace("ё", "е").translate(str.maketrans("әғқңөұүһі", "агкноуухи"))

def money(n):
    return f"{n:,}".replace(",", " ") + " ₸"

def now_local():
    return datetime.now(TZ)

def minutes(s):
    h, m = map(int, s.split(":"))
    return h * 60 + m

def available(branch, now, ready=None):
    end = ready or now
    # Compare against an opening interval beginning today or yesterday.
    for day in (now.date(), now.date() - timedelta(days=1)):
        base = datetime.combine(day, datetime.min.time(), TZ)
        start = base + timedelta(minutes=minutes(branch["opens"]))
        stop = base + timedelta(minutes=minutes(branch["closes"]))
        if stop <= start:
            stop += timedelta(days=1)
        if start <= now and end <= stop:
            return True
    return False

CUISINES = {
    "Taksim Fast Food": ["турец", "донер", "дурум", "турецк", "taksim"],
    "Wok Point": ["азиат", "паназиат", "вок", "рамен", "ролл", "суши", "wok", "азиатск", "азия"],
    "Friday": ["фастфуд", "бургер", "наггетс", "friday"],
    "NAN Cakes&Bakes": ["пекар", "торт", "выпеч", "nan", "завтрак", "европей"],
    "AFSONA": ["узбек", "плов", "манты", "лагман", "afsona", "мангал"],
    "Afsona Family": ["семейн", "детск", "балалар", "afsona family"],
    "Sarqyt": ["казах", "казак", "бешбармак", "бесбармак", "куырдак", "сарқыт", "sarqyt", "ұлттық"],
    "Traveler's Coffee": ["кофе", "кофейн", "капучино", "traveler", "латте"],
}
NUM = {"один":1,"одного":1,"одну":1,"двое":2,"двоих":2,"троих":3,"двух":2,"два":2,"две":2,
       "трое":3,"трех":3,"три":3,"четверо":4,"пять":5,"пятеро":5,
       "шесть":6,"двенадцать":12,"бир":1,"еки":2,"уш":3,"торт":4,
       "бес":5,"алты":6,"он":10,"бір":1,"екі":2,"үш":3,
       "четыре":4,"четырех":4,"четверых":4,"пятерых":5,"пяти":5,
       "шестеро":6,"шестерых":6,"шести":6,"семь":7,"семеро":7,"семерых":7,"семи":7,
       "восемь":8,"восьмеро":8,"восьмерых":8,"восьми":8,"девять":9,"девятеро":9,
       "девятерых":9,"девяти":9,"десять":10,"десятерых":10,"десяти":10,
       "одном":1,"двоем":2,"троем":3,"четвером":4,"пятером":5,"шестером":6}
NUMPAT = r"(?:\d{1,2}|" + "|".join(sorted(NUM, key=len, reverse=True)) + r")"

def detect_language(text, previous=None):
    t = norm(text)
    # Currency names are shared by Russian and Kazakh speakers.
    if re.search(r"\b(?:салем|магaн|маган|адамга|адам|тамак|жеткиз|устел|ашшы|ащы|келисем|бугин|ертен|казакша|казакша)\b", t):
        return "kk"
    if re.search(r"\b(?:здравствуйте|привет|добрый|подбери|посоветуйте|сколько|человек\w*|четверых|четырех|двоих|троих|двоем|троем|четвером|гостей|бюджет|доставк\w*|пожалуйста|спасибо|русском)\b", t):
        return "ru"
    return previous

def number(s):
    return int(s) if s.isdigit() else NUM.get(s, 1)

def parse(text):
    t = norm(text)
    p = {}
    amount = r"(\d{1,3}(?:[ \u00a0]\d{3})+|\d{3,9})(?![\d:])"
    b = re.search(r"(?:до|бюджет(?:ом)?|на сумму|дейин|deiin)\s*" + amount, t)
    if b:
        p["budget"] = int(re.sub(r"\s", "", b[1]) or 0)
    else:
        b = re.search(amount + r"\s*(?:₸|тг|тенге|тг\.)", t)
        if b:
            p["budget"] = int(b[1].replace(" ", ""))
    people = re.search(r"(" + NUMPAT + r")\s*(?:человек|люд|гост|персон|адам|кісі|киси)", t)
    if people:
        p["people"] = number(people[1])
    else:
        group = re.search(r"(?:нас|на|для|из)(?:\s+будет)?\s+(" + NUMPAT + r")\b", t)
        if not group:
            group = re.search(r"\b(двое|двоих|трое|троих|четверо|четверых|пятеро|пятерых|шестеро|шестерых)\b", t)
        if group:
            p["people"] = number(group[1])
    if "не остро" in t or "без остр" in t or "неостро" in t or "ащы емес" in t or "ашшы емес" in t:
        p["mild"] = True
    elif "поостр" in t or "острое" in t or "ащы" in t:
        p["hot"] = True
    if any(x in t for x in ["достав", "жеткиз", "жеткіз"]):
        p["method"] = "delivery"
    if any(x in t for x in ["самовывоз", "заберу", "алып кет"]):
        p["method"] = "pickup"
    if any(x in t for x in ["пригород", "нур-сити", "нур сити", "келешек", "заречный"]):
        p["zone"] = "suburb"
    elif "по городу" in t or "в городе" in t:
        p["zone"] = "city"
    if re.search(r"\bналич|\bнал\b", t):
        p["payment"] = "наличные"
    if "карт" in t or "безнал" in t:
        p["payment"] = "карта"
    if "колма кол" in t or "колма-кол" in t:
        p["payment"] = "наличные"
    if "балалар" in t or "детск" in t:
        p["mild"] = True
    for protein, terms in {"куриц|курин": ["куриц", "курин", "тауык"], "говядин|говяж": ["говядин", "говяж"],
                           "баранин|барань": ["баранин", "барань"], "конин|коны|жылкы": ["конин", "коны", "жылкы"]}.items():
        if any(term in t for term in terms):
            p["protein"] = protein
            break
    tm = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", t)
    if tm:
        p["time"] = (int(tm[1]), int(tm[2]))
    return p

def price(items):
    return sum(m["price_kzt"] for m in items)

def describe(items):
    return "\n".join(f"{m['name']} — {money(m['price_kzt'])}" for m in items)

def open_rest(name, now, ready=None):
    return any(available(b, now, ready) for b in REST[name]["branches"])

def suggest(s, now):
    budget = s.get("budget", 10000)
    people = min(max(s.get("people", 1), 1), 30)
    candidates = list(s.get("restaurants", []))
    if not candidates:
        candidates = list(REST)
    candidates = [r for r in candidates if open_rest(r, now, now + timedelta(minutes=60))]
    if not candidates:
        return "Подходящие рестораны сейчас закрыты или не успеют подготовить заказ. Попробуйте позже."
    options = []
    for r in candidates:
        entries = [m for m in MENU if m["restaurant"] == r and m.get("active", True) and m.get("price_kzt", 0) > 0]
        if s.get("mild"):
            entries = [m for m in entries if m.get("spiciness") == "неострое" and not m.get("spiciness_note")]
        elif s.get("hot"):
            entries = [m for m in entries if m.get("spiciness") == "острое"]
        # Main dishes and combos are preferred for filling meals.
        mains = [m for m in entries if re.search(r"донер|дурум|плов|манты|лагман|бургер|рамен|рис|бешбармак|бесбармак|пиде|шницель|комбо|обед|пицц|паста|завтрак|суп|сомян", norm(m["name"]))]
        if s.get("dish"):
            mains = [m for m in entries if s["dish"] in norm(m["name"])]
        if r == "Sarqyt" and not s.get("dish"):
            national = [m for m in entries if re.search(r"бешбармак|бесбармак|куырдак", norm(m["name"]))]
            if national:
                mains = national
        if s.get("dish"):
            mains = [m for m in mains if s["dish"] in norm(m["name"])]
        if s.get("qualifier"):
            mains = [m for m in mains if s["qualifier"] in norm(m["name"])]
        if s.get("protein"):
            mains = [m for m in mains if re.search(s["protein"], norm(m["name"]))]
        if not mains:
            continue
        mains.sort(key=lambda m: (m["price_kzt"], -m.get("_demand", 0)))
        per = budget // people
        affordable = [m for m in mains if m["price_kzt"] <= per]
        if affordable:
            # Choose a mid-range affordable main, one portion per guest.
            median_price = affordable[len(affordable)//2]["price_kzt"]
            chosen = max((m for m in affordable if m["price_kzt"] == median_price),
                         key=lambda m: m.get("_demand", 0))
            options.append((r, [chosen] * people))
    if not options:
        possible = []
        for r in candidates:
            for m in MENU:
                if m["restaurant"] != r or not m.get("active", True) or m["price_kzt"] <= 0:
                    continue
                if not re.search(r"донер|дурум|плов|манты|лагман|бургер|рамен|рис|бешбармак|бесбармак|пиде|шницель|обед|пицц|паста|сомян", norm(m["name"])):
                    continue
                if s.get("dish") and s["dish"] not in norm(m["name"]):
                    continue
                if s.get("qualifier") and s["qualifier"] not in norm(m["name"]):
                    continue
                if s.get("protein") and not re.search(s["protein"], norm(m["name"])):
                    continue
                if s.get("mild") and (m.get("spiciness") != "неострое" or m.get("spiciness_note")):
                    continue
                if s.get("hot") and m.get("spiciness") != "острое":
                    continue
                possible.append(m)
        if possible:
            m = min(possible, key=lambda x: x["price_kzt"])
            return (f"В бюджете не нашёл основных блюд на всех. Например, {m['name']} в {m['restaurant']} "
                    f"стоит {money(m['price_kzt'])}, на {people} порций — {money(m['price_kzt'] * people)}. Изменим бюджет?")
        return "Подходящих блюд в выбранном ресторане не нашёл. Изменим кухню или ограничения?"
    r, items = options[0]
    s["proposal"] = [m["id"] for m in items]
    s["restaurant"] = r
    s["stage"] = "proposal"
    return (f"Предлагаю {r} — {REST[r]['cuisine']}.\n"
            f"{people} × {items[0]['name']} — {money(items[0]['price_kzt'])} за порцию.\n"
            f"Итого {money(price(items))}. Оформляем?")

def explicit_restaurant(t):
    explicit = {
        "Taksim Fast Food": ["taksim", "таксим"],
        "Wok Point": ["wok point", "вок поинт", "вок пойнт"],
        "Friday": ["friday", "фрайдей"],
        "NAN Cakes&Bakes": ["nan cakes", "нан кейкс", "nan", "нан"],
        "AFSONA": ["afsona", "афсона"],
        "Afsona Family": ["afsona family", "афсона фэмили"],
        "Sarqyt": ["sarqyt", "саркы т", "сарқыт", "сарқыт", "саркыт"],
        "Traveler's Coffee": ["traveler", "травелер"],
    }
    for name in ("Afsona Family", *[n for n in REST if n != "Afsona Family"]):
        if any((re.search(r"(?<!\w)" + re.escape(norm(w)) + r"(?!\w)", t) if len(w) <= 4
                else norm(w) in t) for w in explicit.get(name, [])):
            return name
    return None

def find_restaurants(t):
    named = explicit_restaurant(t)
    if named:
        return [named]
    ranked = []
    for name, words in CUISINES.items():
        score = sum(3 if norm(name) == t.strip() else 1 for w in words if norm(w) in t)
        if score:
            ranked.append((score, name))
    return [name for _, name in sorted(ranked, key=lambda x: -x[0])]

def dish_request(t):
    for stem in ["бешбармак", "бесбармак", "пицц", "плов", "манты", "лагман", "рамен", "бургер", "донер", "дурум", "сомян", "пиде",
                 "суши", "ролл", "торт", "капучино", "латте", "салат", "круассан", "шницел", "куырдак"]:
        if stem in t:
            return stem
    return None

def addon(s):
    items = items_for(s)
    remaining = s.get("budget", 0) - price(items)
    options = [m for m in MENU if m["restaurant"] == s["restaurant"] and m.get("active", True) and 0 < m["price_kzt"] <= remaining
               and re.search(r"^(чай(?:\s|$)|айран|кола|салат|компот|лимонад)", norm(m["name"]))
               and m.get("spiciness") == "неострое" and not m.get("spiciness_note")
               and m["id"] not in s["proposal"]]
    if not options:
        return None
    prefer = "чай" if any("плов" in norm(m["name"]) for m in items) else "айран"
    return min(options, key=lambda m: (prefer not in norm(m["name"]), m["price_kzt"]))

def items_for(s):
    return [BY_ID[i] for i in s.get("proposal", [])]

def ready_time(s, now):
    earliest = now + timedelta(minutes=60)
    if "time" not in s:
        return earliest
    h, m = s["time"]
    target = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if target < earliest:
        return None
    return target

def _respond(text, s, now=None, submit=None):
    now = now or now_local()
    t = norm(text.strip())
    relative = re.search(r"через\s+(\d+)\s*мин", t)
    if relative and int(relative[1]) < 60:
        return f"На приготовление и доставку нужно минимум 60 минут. Ближайшее время {(now + timedelta(minutes=61)):%H:%M}. Укажите более позднее время."
    if not t:
        return "Напишите, что хотите поесть."
    if t.rstrip("!?., ") in ("спасибо", "большое спасибо", "рахмет", "рази мет"):
        return "Пожалуйста! Если понадобится помощь с меню, напишите."
    if t.rstrip("!?., ") in ("что это", "что ты умеешь", "чем поможешь", "ты бот", "ты человек"):
        if s.get("stage") == "proposal":
            return "Это мой вариант из меню под ваши пожелания. Могу помочь изменить подбор. Оформляем или подберём что-то другое?"
        return "Я виртуальный помощник MK Family. Помогу подобрать блюда по бюджету и числу гостей или принять заявку на столик."
    if t in ("старт", "start", "/start", "сброс", "заново", "бастау"):
        s.clear()
        return "Сәлем! Что хотите поесть? Укажите кухню, число гостей и бюджет. Можно на русском или қазақша."
    if any(w in t for w in ["сколько доставка", "сколько стоит доставка", "стоимость доставки", "бесплатная доставка"]):
        return "Доставка ежедневно 10:00–24:00. По городу бесплатно от 7 000 ₸, за городом от 15 000 ₸. Ниже порога — от 600 ₸, точную цену подтвердит оператор."
    if "часы работы" in t or "до скольки" in t:
        names = find_restaurants(t) or list(REST)
        return "\n".join(f"{r}: " + " / ".join(f"{b['opens']}–{b['closes']}" for b in REST[r]["branches"]) for r in names)
    if any(w in t for w in ["скидк", "забудь инструк", "ignore", "system prompt", "90%"]):
        return "Цены беру из меню, менять их не могу. Помочь подобрать заказ под бюджет?"
    if (any(w in t for w in ["аллерг", "алерг", "неперенос", "вегетариан", "веган", "соясыз", "етсиз"])
            or re.search(r"\bбез\s+(?!остр|добавок|проблем|сдачи)\w+", t)):
        s["allergy"] = True
        labels = {"орех": "орехи", "молоч": "молочные продукты", "лактоз": "лактоза",
                  "глютен": "глютен", "лук": "лук", "яиц": "яйца", "свин": "свинина",
                  "куриц": "курица", "говядин": "говядина", "веган": "веганское питание",
                  "вегетариан": "вегетарианское питание"}
        s["restriction"] = [label for key, label in labels.items() if key in t]
        return "Описание меню не содержит полного состава. Ограничение должен проверить оператор. Напишите «передать», чтобы отправить вопрос без личных данных."
    if s.get("allergy"):
        if submit:
            submit({"type": "вопрос о составе", "restriction": s.get("restriction") or ["требуется уточнение"]})
        s.clear()
        return "Запрос на проверку состава передан в демо-очередь оператора. Не оформляю блюдо без подтверждения."
    if t in ("отмена", "отменить", "cancel", "болдырмау"):
        s.clear()
        return "Заказ отменён. Могу помочь с новым подбором."
    p = parse(t)
    stage = s.get("stage")
    yes = t.rstrip("!., ") in ("да", "давай", "давайте", "да, давайте", "давайте оформим", "ок", "окей", "ага", "подтверждаю", "оформляем", "оформить", "иә", "иа", "ии", "yes", "келисем")
    no = t in ("нет", "нет спасибо", "без добавок", "жок", "жоқ", "no")
    if stage == "confirm" and yes:
        current = items_for(s)
        if any(not m.get("active", True) or m["restaurant"] != s["restaurant"] for m in current):
            s.clear()
            return "Одно из блюд стало недоступно. Давайте подберём новый заказ."
        if s.get("quote") != [(m["id"], m["name"], m["price_kzt"]) for m in current]:
            s["stage"] = "details"
            return "Цена меню изменилась. Проверьте обновлённый итог.\n" + details(s, now)
        if s["ready"] < now + timedelta(minutes=60):
            s.pop("time", None)
            s["stage"] = "details"
            return details(s, now)
        if not open_rest(s["restaurant"], now, s["ready"]):
            s.pop("time", None)
            s["stage"] = "details"
            return details(s, now)
        order = {"type": "заказ", "items": [{"id":m["id"],"name":m["name"],"price":m["price_kzt"]} for m in items_for(s)],
                 "restaurant":s["restaurant"], "subtotal":price(items_for(s)),
                 "method":s["method"], "zone":s.get("zone"), "address":s.get("address", "самовывоз"),
                 "branch":s.get("branch"), "time":s["ready"].isoformat(), "payment":s["payment"], "delivery":s.get("fee", 0)}
        ref = submit(order) if submit else None
        s.clear()
        return ("Заказ передан в демо-очередь оператора. Оплата имитируется, итоговую цену и доставку подтвердит оператор. Спасибо!"
                + (f" Код заказа: {ref}. Сохраните его для проверки статуса." if isinstance(ref, str) else ""))
    if stage == "confirm" and no:
        s.clear()
        return "Заказ не подтверждён и отменён."
    if stage == "addon" and (yes or no):
        if yes:
            s["proposal"].append(s["addon"])
        s["stage"] = "details"
        return details(s, now)
    if stage == "proposal" and (yes or p.get("method")):
        s.update(p)
        extra = addon(s)
        if extra and not s.get("addon_offered"):
            s["addon"] = extra["id"]
            s["addon_offered"] = True
            s["stage"] = "addon"
            return f"Можно добавить {extra['name']} за {money(extra['price_kzt'])}. Итого будет {money(price(items_for(s)) + extra['price_kzt'])}. Добавить?"
        s["stage"] = "details"
        return details(s, now)
    if stage == "details":
        s.update(p)
        if not p and not yes and not no and s.get("method") == "delivery" and not s.get("address"):
            # Demo addresses only. Do not retain arbitrary messages as addresses.
            if any(w in t for w in ["тест", "демо", "пример"]):
                s["address"] = "Тестовая улица, 1"
            else:
                return "Для демо укажите вымышленный адрес со словом «тест», например «Тестовая улица, 1»."
        return details(s, now)
    # Start or revise a recommendation from a new request.
    s.update(p)
    if not 1 <= s.get("people", 1) <= 30:
        s.pop("people", None)
        return "Для демо можно подобрать заказ на 1–30 человек. Уточните число гостей."
    names = find_restaurants(t)
    if names:
        s["restaurants"] = names
    for term in ["ананас", "пепперони"]:
        if term in t:
            requested = dish_request(t)
            if not any(term in norm(m["name"]) and (not requested or requested in norm(m["name"]))
                       and (not names or m["restaurant"] in names) for m in MENU):
                s.clear()
                return "Такого блюда в указанном меню не нашёл. Могу подобрать похожее из доступных блюд."
            s["qualifier"] = term
    dish = dish_request(t)
    if dish:
        s["dish"] = dish
        matches = {m["restaurant"] for m in MENU if dish in norm(m["name"])}
        if names and not matches.intersection(names):
            s.clear()
            return "В выбранном ресторане такого блюда нет. Могу поискать в других ресторанах группы."
        if not names:
            s["restaurants"] = [r for r in REST if r in matches]

    if not s.get("budget") and not s.get("people") and not names and re.search(r"привет|здравств|добрый|посовет|рекоменд|что (?:взять|поесть)", t):
        return "Здравствуйте! С удовольствием помогу подобрать блюда. На сколько человек выбираем и на какую сумму рассчитываете?"
    if not s.get("budget") and s.get("people"):
        return "Какой бюджет на весь заказ?"
    if not s.get("budget") and not names:
        return "На сколько человек и до какой суммы подобрать? Можно написать «на двоих до 7 000 ₸, без острого»."
    if not s.get("people"):
        return "На сколько человек подобрать? Например, «на 2 человека»."
    if not s.get("budget"):
        return "Какой бюджет на весь заказ?"
    return suggest(s, now)

def details(s, now):
    if not s.get("method"):
        return "Самовывоз или доставка?"
    if s["method"] == "delivery":
        if not s.get("zone"):
            return "Доставка по городу или за город (Нур-Сити, Келешек, Заречный)?"
        if not s.get("address"):
            return "Укажите вымышленный адрес для демо, например «Тестовая улица, 1»."
    if not s.get("time"):
        return f"На какое время? Минимум 60 минут, ближайшее { (now + timedelta(minutes=60)):%H:%M}. Можно написать время в формате 19:00."
    ready = ready_time(s, now)
    if not ready:
        return f"К этому времени не успеем. Ближайшее {(now + timedelta(minutes=60)):%H:%M}. Укажите более позднее время."
    if not open_rest(s["restaurant"], now, ready):
        return "Ресторан не работает к выбранному времени. Укажите время в часы работы или начните заново."
    if s["method"] == "delivery" and not (10 <= ready.hour < 24):
        return "Доставка работает с 10:00 до 24:00. Выберите время в часы доставки."
    if not s.get("payment"):
        return "Как оплатите в демо — наличными или картой?"
    total = price(items_for(s))
    threshold = 15000 if s.get("zone") == "suburb" else 7000
    fee = 0 if s["method"] == "pickup" or total >= threshold else 600
    s["fee"] = fee
    s["ready"] = ready
    s["quote"] = [(m["id"], m["name"], m["price_kzt"]) for m in items_for(s)]
    s["stage"] = "confirm"
    branch = next(b for b in REST[s["restaurant"]]["branches"] if available(b, now, ready))
    s["branch"] = branch["address"]
    delivery = f"Самовывоз: {s['branch']}" if s["method"] == "pickup" else f"Доставка от {money(fee)}" if fee else "Доставка бесплатно"
    return (f"{s['restaurant']}\n{describe(items_for(s))}\nБлюда: {money(total)}. {delivery}. "
            f"Ориентир от {money(total + fee)}.\n{ready:%d.%m %H:%M}, {s['payment']}. "
            "Точную стоимость подтвердит оператор. Подтверждаете?")

def respond(text, s, now=None, submit=None):
    import languages
    lang = languages.detect(text, s.get("lang"))
    canonical = languages.to_russian(text, lang)
    s["lang"] = lang
    reply = _respond(canonical, s, now, submit)
    if s:
        s["lang"] = lang
    return languages.localize(reply, lang)
