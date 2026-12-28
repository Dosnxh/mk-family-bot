"""Offline language selection, input aliases and localized chat messages."""
import re


def fold(text):
    return text.lower().replace("ё", "е").translate(str.maketrans("әғқңөұүһі", "агкноуухи"))


def detect(text, previous=None):
    t = fold(text)
    # Short replies and numbers inherit the conversation language.
    if re.fullmatch(r"[\s\d:₸,.!?+-]+", t) or t.strip(" !?.,") in {
        "да", "нет", "ок", "ага", "yes", "no", "ok", "иа", "жок"
    }:
        return previous or ("en" if t.strip() in {"yes", "no"} else "ru")
    if re.fullmatch(r"[\s\d.,]+(?:₸|тг|тенге|tenge)[\s.!]*", t):
        return previous or "ru"
    kk = re.findall(r"\b(?:салем|салеметсиз бе|рахмет|ракмет|маган|бизге|адамга|адам|адамбыз|торт|екi|еки|уш|бес|алты|жеткизу|жеткизип|устел|брондау|канша|бугин|ертен|ащы|ашшы|казакша|керек|бериниз|корсети[nн]из|болама|бола ма|тапсырыс|жок|иa|калай)\b", t)
    ru = re.findall(r"\b(?:здравствуйте|привет|добрый|подбери\w*|посовет\w*|рекоменд\w*|сколько|человек\w*|гостей|четверых|двоих|троих|бюджет\w*|доставк\w*|заказ\w*|столик\w*|заброни\w*|пожалуйста|спасибо|хочу|можно|нужно|на|до|без)\b", t)
    en = re.findall(r"\b(?:hello|hi|hey|please|recommend\w*|suggest\w*|what|which|want|would|for|people|guests|person|persons|budget|under|within|book\w*|table|reserv\w*|delivery|pickup|takeaway|cash|card|tomorrow|today|allerg\w*|hours|menu|food|order\w*|thanks|thank|english|russian|kazakh)\b", t)
    kk += re.findall(r"\b(?:усынасыз\w*|тагам\w*|мазир\w*|багасы|багасын|тандай\w*|куны)\b", t)
    en += re.findall(r"\b(?:pizza|sushi|ramen|burger|pasta)\b", t)
    kk += re.findall(r"\bжангак\w*\b", t)
    en += re.findall(r"\b(?:hungry|like|could|can|how|good|morning|evening|something|spicy|mild|without|where|when|need|open|close|cancel|coffee|breakfast|salad|address)\b", t)
    if re.search(r"\b(?:in english|speak english)\b", t):
        return "en"
    if re.search(r"\b(?:на русском|по-русски|in russian|speak russian)\b", t):
        return "ru"
    if re.search(r"\b(?:казакша|на казахском|in kazakh|speak kazakh)\b", t):
        return "kk"
    if en and (len(en) >= len(ru) and len(en) >= len(kk)):
        return "en"
    if kk and (len(kk) > len(ru) or any(w in t for w in ("адамга", "салем", "маган", "казакша", "устел", "жеткизу"))):
        return "kk"
    if ru or re.search(r"[а-я]", t):
        return "ru"
    if en:
        return "en"
    return previous or "ru"


EN_WORDS = {
    "dairy free": "без молочного", "without dairy": "без молочного",
    "for children": "для детей", "for kids": "для детей", "light meal": "легкое",
    "comfort food": "уютное", "hearty": "сытное", "snack": "перекус", "option": "вариант",
    "in the city": "по городу", "outside the city": "за город",
    "test street": "Тестовая улица", "test": "тест",
    "gluten free": "без глютена", "nut free": "без орехов", "no nuts": "без орехов",
    "vegan": "веган", "table": "столик",
    "pasta": "паста", "food": "еда", "street": "улица",
    "status of my order": "статус заказа", "order status": "статус заказа",
    "cancel my order": "отменить заказ", "booking status": "статус бронирования",
    "how much is delivery": "стоимость доставки", "delivery fee": "стоимость доставки",
    "opening hours": "часы работы", "where is": "где находится",
    "what do you recommend": "что посоветуете", "what would you recommend": "что посоветуете",
    "book a table": "забронировать столик", "reserve a table": "забронировать столик",
    "table reservation": "бронирование столика", "no thanks": "нет спасибо",
    "yes please": "да", "of course": "да", "start over": "заново",
    "up to": "до", "less than": "до", "around": "около", "under": "до",
    "for": "на", "people": "человека", "persons": "человека", "person": "человека",
    "guests": "гостей", "guest": "гостя", "budget": "бюджет",
    "not spicy": "неострое", "mild": "неострое", "spicy": "острое",
    "without": "без", "allergy": "аллергия", "allergic": "аллергия",
    "nuts": "орехи", "peanuts": "орехи", "chicken": "курица", "beef": "говядина",
    "lamb": "баранина", "horse meat": "конина", "vegetarian": "вегетарианский",
    "asian": "азиатская", "turkish": "турецкая", "uzbek": "узбекская",
    "kazakh": "казахская", "european": "европейская", "fast food": "фастфуд",
    "pizza": "пицца", "pilaf": "плов", "rice": "рис", "dumplings": "манты",
    "sushi": "суши", "rolls": "роллы", "burger": "бургер", "ramen": "рамен",
    "kebab": "донер", "coffee": "кофе", "breakfast": "завтрак", "salad": "салат",
    "delivery": "доставка", "pick up": "самовывоз", "pickup": "самовывоз",
    "takeaway": "самовывоз", "cash": "наличными", "card": "картой",
    "tomorrow": "завтра", "today": "сегодня", "please": "", "hello": "привет",
    "hi": "привет", "hey": "привет", "thanks": "спасибо", "thank you": "спасибо",
    "yes": "да", "no": "нет", "cancel": "отмена", "book": "забронировать",
    "recommend": "посоветуете", "suggest": "посоветуете", "want": "хочу",
    "order": "заказ", "menu": "меню", "tenge": "тенге", "start over": "заново", "start": "старт",
}
EN_NUM = dict(zip("one two three four five six seven eight nine ten eleven twelve".split(), range(1, 13)))


def _to_russian(text, lang):
    if lang == "en":
        t = text.lower()
        t = re.sub(r"\b\d{1,3}(?:,\d{3})+\b", lambda m: m[0].replace(",", ""), t)
        def clock(m):
            h = int(m[1]) % 12 + (12 if m[3].lower() == "pm" else 0)
            return f"{h:02d}:{m[2] or '00'}"
        t = re.sub(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", clock, t)
        t = re.sub(r"\b(" + "|".join(EN_NUM) + r")\b", lambda m: str(EN_NUM[m[0]]), t)
        # A bare "for 4" is also a guest count.
        t = re.sub(r"\bfor\s+(\d{1,2})\b(?!\s*(?:people|persons|guests|tenge|₸|:))", r"на \1 человека", t)
        pattern = r"\b(?:" + "|".join(re.escape(k) for k in sorted(EN_WORDS, key=len, reverse=True)) + r")\b"
        return re.sub(pattern, lambda m: EN_WORDS[m[0]], t, flags=re.I).strip()
    if lang == "kk":
        t = fold(text)
        aliases = {
            "сутсиз": "без молочного", "балаларга": "для детей", "женил": "легкое",
            "кала ишинде": "по городу", "кала сыртына": "за город",
            "азиялык асхана": "азиатская кухня", "тапсырыс мертебеси": "статус заказа",
            "жеткизу канша турады": "стоимость доставки", "жеткизу канша": "стоимость доставки",
            "жангагсыз": "без орехов", "жангаксыз": "без орехов",
            "бронь керек": "забронировать столик", "бронь": "забронировать столик",
            "палау": "плов", "сорпа": "суп", "тауык": "курица",
            "устел брондау": "забронировать столик", "устелге бронь": "забронировать столик",
            "жеткизу багасы": "стоимость доставки", "жумыс уакыты": "часы работы",
            "мекенжай": "адрес ресторан", "бугин": "сегодня", "ертен": "завтра",
            "колма кол": "наличными", "картамен": "картой", "алып кету": "самовывоз",
            "жеткизу": "доставка", "ащы емес": "неострое", "ашшы емес": "неострое",
            "казакша": "", "салеметсиз бе": "здравствуйте", "салем": "привет",
            "рахмет": "спасибо", "ракмет": "спасибо", "жок": "нет", "иа": "да",
            "торт": "четыре", "бес": "пять", "алты": "шесть",
        }
        # Keep the numeric form used by the existing parser.
        for k, v in sorted(aliases.items(), key=lambda x: -len(x[0])):
            t = re.sub(r"\b" + re.escape(k) + r"\b", v, t)
        t = re.sub(r"\b(\d+|четыре|пять|шесть|бир|еки|уш|торт|бес|алты)\s+адам(?:га|быз)?\b", r"\1 человека", t)
        t = re.sub(r"\b(\d+)\s*тенгеге\s*дейин\b", r"до \1 тенге", t)
        return t.strip()
    return text


def to_russian(text, lang):
    # Request codes are case sensitive and must survive translation unchanged.
    parts = re.split(r"(?<![A-Za-z0-9_-])([A-Za-z0-9_-]{22})(?![A-Za-z0-9_-])", text)
    return "".join(part if n % 2 else _to_russian(part, lang) for n, part in enumerate(parts))


# These are translations of bot messages. Menu and restaurant names remain
# identifiable as entries in the operator's catalog.
MESSAGES = {
    "Напишите, что хотите поесть.": ("Не жегіңіз келеді? Жазыңыз.", "What would you like to eat?"),
    "Пожалуйста! Если понадобится помощь с меню, напишите.": ("Оқасы жоқ! Мәзір бойынша көмек керек болса, жазыңыз.", "You're welcome! Let me know if you need help with the menu."),
    "Это мой вариант из меню под ваши пожелания. Могу помочь изменить подбор. Оформляем или подберём что-то другое?": ("Бұл — қалауыңызға сай мәзірдегі нұсқа. Өзгертейік пе, әлде тапсырыс береміз бе?", "This is my menu suggestion for your request. Would you like to order it or try another option?"),
    "Я виртуальный помощник MK Family. Помогу подобрать блюда по бюджету и числу гостей или принять заявку на столик.": ("Мен MK Family виртуалды көмекшісімін. Бюджет пен адам санына қарай тағам таңдап, үстелге өтінім қабылдаймын.", "I'm the MK Family virtual assistant. I can suggest dishes for your budget and group size or take a table request."),
    "Сәлем! Что хотите поесть? Укажите кухню, число гостей и бюджет. Можно на русском или қазақша.": ("Сәлем! Не жегіңіз келеді? Тағам түрін, адам санын және бюджетті жазыңыз.", "Hello! What would you like to eat? Tell me the cuisine, group size and budget."),
    "Доставка ежедневно 10:00–24:00. По городу бесплатно от 7 000 ₸, за городом от 15 000 ₸. Ниже порога — от 600 ₸, точную цену подтвердит оператор.": ("Жеткізу күн сайын 10:00–24:00. Қала ішінде 7 000 ₸ бастап, қала сыртында 15 000 ₸ бастап тегін. Одан төмен сомаға 600 ₸ бастап, нақты бағасын оператор растайды.", "Delivery is available daily 10:00–24:00. It is free from 7,000 ₸ in the city and 15,000 ₸ outside the city. Otherwise, it starts at 600 ₸. The operator will confirm the price."),
    "Цены беру из меню, менять их не могу. Помочь подобрать заказ под бюджет?": ("Бағалар мәзірден алынады, оларды өзгерте алмаймын. Бюджетке сай таңдап берейін бе?", "Prices come from the menu and I can't change them. Shall I find something within your budget?"),
    "Описание меню не содержит полного состава. Ограничение должен проверить оператор. Напишите «передать», чтобы отправить вопрос без личных данных.": ("Мәзірде толық құрам жоқ. Оны оператор тексеруі керек. Жеке деректерсіз сұрақ жіберу үшін «передать» деп жазыңыз.", "The menu does not list the full ingredients. An operator needs to check. Write “передать” to send the question without personal data."),
    "Запрос на проверку состава передан в демо-очередь оператора. Не оформляю блюдо без подтверждения.": ("Құрамды тексеру сұрағы демо кезегіндегі операторға жіберілді. Растамай тапсырыс бермеймін.", "The ingredient check was sent to the demo operator queue. I won't order the dish without confirmation."),
    "Заказ отменён. Могу помочь с новым подбором.": ("Тапсырыс тоқтатылды. Жаңа таңдау жасауға көмектесемін.", "The order was cancelled. I can help you choose something else."),
    "Заказ не подтверждён и отменён.": ("Тапсырыс расталмады және тоқтатылды.", "The order was not confirmed and has been cancelled."),
    "Одно из блюд стало недоступно. Давайте подберём новый заказ.": ("Тағамдардың бірі қолжетімсіз болды. Жаңа тапсырыс таңдайық.", "One of the dishes is no longer available. Let's choose a new order."),
    "Ресторан не работает к выбранному времени. Укажите время в часы работы или начните заново.": ("Мейрамхана таңдалған уақытта жұмыс істемейді. Жұмыс уақытын таңдаңыз немесе қайта бастаңыз.", "The restaurant is closed at that time. Please choose a time during opening hours or start again."),
    "Доставка работает с 10:00 до 24:00. Выберите время в часы доставки.": ("Жеткізу 10:00–24:00 аралығында. Осы уақытты таңдаңыз.", "Delivery runs from 10:00 to 24:00. Please choose a time within those hours."),
    "Как оплатите в демо — наличными или картой?": ("Демода қалай төлейсіз — қолма-қол ма, картамен бе?", "For the demo, would you pay by cash or card?"),
    "Самовывоз или доставка?": ("Өзіңіз алып кетесіз бе, әлде жеткізу керек пе?", "Pickup or delivery?"),
    "Доставка по городу или за город (Нур-Сити, Келешек, Заречный)?": ("Қала ішінде ме, әлде қала сыртына ма (Нур-Сити, Келешек, Заречный)?", "Delivery in the city or outside it (Nur-City, Keleshek, Zarechny)?"),
    "Укажите вымышленный адрес для демо, например «Тестовая улица, 1».": ("Демо үшін ойдан шығарылған мекенжай жазыңыз, мысалы «Тестовая улица, 1».", "For the demo, enter a fictional address, for example “Test Street, 1”."),
    "На сколько человек и до какой суммы подобрать? Можно написать «на двоих до 7 000 ₸, без острого».": ("Неше адамға және қандай бюджетке таңдайық? Мысалы, «екі адамға 7 000 ₸ дейін, ащы емес».", "How many people and what is your total budget? For example, “for two, up to 7,000 ₸, not spicy”."),
    "На сколько человек подобрать? Например, «на 2 человека».": ("Неше адамға керек? Мысалы, «екі адамға».", "How many people is it for? For example, “for 2 people”."),
    "На сколько человек выбрать и на какую сумму рассчитываете?": ("Неше адамға және қандай бюджетке таңдайық?", "How many people is it for, and what is your budget?"),
    "Какой бюджет на весь заказ?": ("Барлық тапсырысқа бюджет қанша?", "What is your total budget?"),
    "Подходящие рестораны сейчас закрыты или не успеют подготовить заказ. Попробуйте позже.": ("Сәйкес мейрамханалар жабық немесе тапсырысты дайындап үлгермейді. Кейінірек көріңіз.", "The suitable restaurants are closed or cannot prepare the order in time. Please try later."),
    "Подходящих блюд в выбранном ресторане не нашёл. Изменим кухню или ограничения?": ("Бұл мейрамханада сәйкес тағам таппадым. Тағам түрін немесе шарттарды өзгертеміз бе?", "I couldn't find a suitable dish at that restaurant. Would you like to change the cuisine or requirements?"),
    "Такого блюда в указанном меню не нашёл. Могу подобрать похожее из доступных блюд.": ("Бұл мәзірде ондай тағам табылмады. Ұқсас тағам таңдап бере аламын.", "I couldn't find that dish on the menu. I can suggest a similar available dish."),
    "В выбранном ресторане такого блюда нет. Могу поискать в других ресторанах группы.": ("Таңдалған мейрамханада бұл тағам жоқ. Басқа мейрамханалардан іздей аламын.", "That dish isn't in the selected restaurant. I can look at the other restaurants."),
    "Для демо можно подобрать заказ на 1–30 человек. Уточните число гостей.": ("Демода 1–30 адамға таңдай аламын. Адам санын нақтылаңыз.", "The demo supports 1–30 people. Please confirm the group size."),
    "В каком заведении хотите столик?": ("Қай мекемеде үстел керек?", "Which restaurant would you like a table at?"),
    "На сколько гостей нужен столик?": ("Неше адамға үстел керек?", "How many guests is the table for?"),
    "На какую дату? Можно написать «сегодня», «завтра» или дату ГГГГ-ММ-ДД.": ("Қай күнге? Бүгін, ертең немесе ЖЖЖЖ-АА-КК түрінде жазыңыз.", "For what date? You can say today, tomorrow or use YYYY-MM-DD."),
    "Укажите дату в формате ГГГГ-ММ-ДД.": ("Күнді ЖЖЖЖ-АА-КК түрінде жазыңыз.", "Please enter the date as YYYY-MM-DD."),
    "Эта дата уже прошла. На какую дату перенести?": ("Бұл күн өтіп кетті. Қай күнге ауыстырамыз?", "That date has passed. Which date would you prefer?"),
    "К какому времени нужен столик? Например, 19:00.": ("Қай уақытқа үстел керек? Мысалы, 19:00.", "What time would you like the table? For example, 19:00."),
    "Это время уже прошло. Укажите более позднее время.": ("Бұл уақыт өтіп кетті. Кейінгі уақытты таңдаңыз.", "That time has passed. Please choose a later time."),
    "Выберите адрес заведения.": ("Мекенжайды таңдаңыз.", "Please select a location."),
    "Укажите номер адреса из списка.": ("Тізімнен мекенжай нөмірін жазыңыз.", "Please enter the location number from the list."),
    "Начните новую заявку на столик.": ("Үстелге жаңа өтінім бастаңыз.", "Please start a new table request."),
    "Укажите новое время для столика.": ("Үстелге жаңа уақытты жазыңыз.", "Please choose a new time for the table."),
    "Не удалось проверить заявку. Начните бронирование заново.": ("Өтінімді тексере алмадым. Қайта бастаңыз.", "I couldn't verify the request. Please start the booking again."),
    "Заявка отменена.": ("Өтінім тоқтатылды.", "The request was cancelled."),
    "Подтвердите заявку словом «да» или отмените её.": ("«Иә» деп растаңыз немесе өтінімді тоқтатыңыз.", "Reply “yes” to confirm or cancel the request."),
    "Заявка передана оператору. Столик будет забронирован после подтверждения заведения.": ("Өтінім операторға жіберілді. Үстел мекеме растағаннан кейін брондалады.", "The request was sent to the operator. The table will be booked after the restaurant confirms."),
    "Заказ передан в демо-очередь оператора. Оплата имитируется, итоговую цену и доставку подтвердит оператор. Спасибо!": ("Тапсырыс демо кезегіндегі операторға жіберілді. Төлем демо режимінде. Соңғы баға мен жеткізуді оператор растайды. Рақмет!", "The order was sent to the demo operator queue. Payment is simulated. The operator will confirm the final price and delivery. Thank you!"),
    "Дневной лимит AI-запросов исчерпан. Попробуйте завтра или обратитесь к оператору.": ("Күндік AI сұрау шегі аяқталды. Ертең көріңіз немесе операторға хабарласыңыз.", "The daily AI request limit has been reached. Please try tomorrow or contact the operator."),
    "Сервис подбора временно недоступен. Попробуйте ещё раз позже.": ("Таңдау қызметі уақытша қолжетімсіз. Кейінірек көріңіз.", "The recommendation service is temporarily unavailable. Please try again later."),
    "Укажите код заказа или бронирования из сообщения о передаче оператору.": ("Операторға жіберілген хабарламадағы тапсырыс немесе брондау кодын жазыңыз.", "Please enter the order or booking code from the confirmation message."),
    "Заявка с таким кодом не найдена.": ("Мұндай коды бар өтінім табылмады.", "No request was found with that code."),
    "Запрос на отмену передан оператору.": ("Тоқтату сұрағы операторға жіберілді.", "The cancellation request was sent to the operator."),
}

MESSAGES["Здравствуйте! С удовольствием помогу подобрать блюда. На сколько человек выбираем и на какую сумму рассчитываете?"] = (
    "Сәлеметсіз бе! Тағам таңдауға көмектесемін. Неше адамға және қандай бюджетке таңдайық?",
    "Hello! I'd be happy to help. How many people is it for, and what is your budget?",
)
MESSAGES.update({
    "Подходящего набора в рамках бюджета и пожеланий не нашёл. Уточните бюджет или выберем другую кухню?": ("Бюджет пен қалауға сай жиынтық табылмады. Бюджетті нақтылаймыз ба, әлде басқа асхана таңдаймыз ба?", "I couldn't find a set within your budget and preferences. Would you like to change the budget or cuisine?"),
    "Не нашёл позиций с достаточно подробным составом для проверки без молочного. Попросите оператора уточнить состав и возможные следы молочных продуктов.": ("Сүтсіз екенін тексеруге құрамы жеткілікті тағам табылмады. Құрамын және сүт іздерінің бар-жоғын оператордан нақтылаңыз.", "I couldn't find enough ingredient information to check dairy-free options. Ask the operator to verify ingredients and possible traces of dairy."),
    "Не нашёл позиций с достаточно подробным составом для проверки без молочного. Напишите «передать», чтобы оператор уточнил состав и возможные следы молочных продуктов.": ("Сүтсіз екенін тексеруге құрамы жеткілікті тағам табылмады. Құрамы мен сүт іздерін оператор тексеруі үшін «жолдау» деп жазыңыз.", "I couldn't find enough ingredient information to check dairy-free options. Write “send” to ask the operator to verify ingredients and possible traces of dairy."),
    "Передал оператору просьбу проверить молочные продукты в составе. Заказ пока не оформлен; состав нужно подтвердить.": ("Сүт өнімдерін тексеру сұрағы операторға жіберілді. Құрам расталғанша тапсырыс рәсімделмейді.", "The dairy check was sent to the operator. The order has not been placed; ingredients need confirmation."),
    "Хорошо. Какой вариант подберём вместо этого?": ("Жақсы. Оның орнына қандай нұсқа таңдайық?", "Sure. What would you like instead?"),
    "Сначала выберем блюда и подтвердим подбор.": ("Алдымен тағамдарды таңдап, растау керек.", "Let's choose and confirm the dishes first."),
    "Уточните, пожалуйста, что вы хотите заказать.": ("Не тапсырыс бергіңіз келетінін нақтылаңыз.", "What would you like to order?"),
    "Сначала завершите текущий заказ или напишите «отмена».": ("Алдымен қазіргі тапсырысты аяқтаңыз немесе «тоқтату» деп жазыңыз.", "Please finish the current order or write “cancel”."),
    "Какой бюджет на весь заказ и на сколько человек?": ("Барлық тапсырысқа бюджет қанша және неше адамға?", "What is the total budget and how many people is it for?"),
    "Уточните ресторан или кухню.": ("Мейрамхананы немесе асхана түрін нақтылаңыз.", "Which restaurant or cuisine would you prefer?"),
    "В выбранном ресторане не удалось подтвердить подходящее блюдо. Рассмотрим другой ресторан?": ("Таңдалған мейрамханада сәйкес тағам расталмады. Басқа мейрамхананы қарайық па?", "I couldn't verify a suitable dish at that restaurant. Try another restaurant?"),
    "Ресторан сейчас закрыт или не успеет подготовить заказ. Выберем другой?": ("Мейрамхана жабық немесе тапсырысты дайындап үлгермейді. Басқасын таңдайық па?", "The restaurant is closed or cannot prepare the order in time. Try another?"),
    "Не удалось проверить подбор. Уточните запрос.": ("Таңдауды тексере алмадым. Сұрауды нақтылаңыз.", "I couldn't verify the selection. Please clarify your request."),
    "Не удалось подтвердить неострый вариант. Уточните пожелания.": ("Ащы емес нұсқаны растай алмадым. Қалауыңызды нақтылаңыз.", "I couldn't verify a mild option. Please clarify your request."),
    "Не удалось подтвердить острый вариант. Уточните пожелания.": ("Ащы нұсқаны растай алмадым. Қалауыңызды нақтылаңыз.", "I couldn't verify a spicy option. Please clarify your request."),
    "Не нашёл подтверждённого набора. Уточните блюдо или бюджет.": ("Расталған жиынтық табылмады. Тағамды немесе бюджетті нақтылаңыз.", "I couldn't verify a suitable set. Please clarify the dish or budget."),
    "Не нашёл подтверждённого варианта запрошенного блюда. Уточните запрос.": ("Сұралған тағамның расталған нұсқасы табылмады. Сұрауды нақтылаңыз.", "I couldn't verify that dish. Please clarify your request."),
    "Не удалось подтвердить запрошенный состав по меню.": ("Сұралған құрамды мәзірден растай алмадым.", "I couldn't verify the requested ingredients from the menu."),
    "Не удалось подтвердить запрошенный ингредиент по названиям меню.": ("Сұралған ингредиентті мәзір атауларынан растай алмадым.", "I couldn't verify the requested ingredient from the menu names."),
    "Подбор превышает бюджет. Уточните бюджет или выберем другое блюдо.": ("Таңдау бюджеттен асады. Бюджетті нақтылаңыз немесе басқа тағам таңдайық.", "The selection exceeds your budget. Please adjust the budget or choose another dish."),
})

CUISINES = {
    "турецкий фастфуд": ("түрік фастфуды", "Turkish fast food"),
    "паназиатская кухня": ("паназиялық асхана", "Pan-Asian cuisine"),
    "халал-фастфуд": ("халал фастфуд", "Halal fast food"),
    "кафе-пекарня, турецкая и европейская кухня": ("наубайхана-кафе, түрік және еуропалық асхана", "café bakery, Turkish and European cuisine"),
    "восточная кухня": ("шығыс асханасы", "Eastern cuisine"),
    "семейный ресторан, восточная и азиатская кухня": ("отбасылық мейрамхана, шығыс және азиялық асхана", "family restaurant, Eastern and Asian cuisine"),
    "казахская национальная кухня": ("қазақтың ұлттық асханасы", "Kazakh national cuisine"),
    "кофейня с европейской кухней": ("еуропалық асханасы бар кофехана", "coffee shop with European cuisine"),
}
STATUSES = {
    "подтверждено": ("расталды", "confirmed"), "готовится": ("дайындалуда", "preparing"),
    "готово": ("дайын", "ready"), "выдано": ("берілді", "collected"),
    "отклонено": ("қабылданбады", "declined"), "отменено": ("тоқтатылды", "cancelled"),
    "запрошена отмена": ("тоқтату сұралды", "cancellation requested"),
    "ожидает подтверждения": ("растауды күтуде", "awaiting confirmation"),
}
FOOD = {
    "завтрак": ("таңғы ас", "breakfast"), "с": ("", "with"), "со": ("", "with"),
    "гренками": ("қызартылған нанмен", "croutons"), "плов": ("палау", "pilaf"),
    "манты": ("мәнті", "manti"), "лагман": ("лағман", "lagman"),
    "донер": ("дөнер", "doner"), "бургер": ("бургер", "burger"),
    "пицца": ("пицца", "pizza"), "рамен": ("рамен", "ramen"),
    "суши": ("суши", "sushi"), "роллы": ("роллдар", "rolls"),
    "салат": ("салат", "salad"), "суп": ("сорпа", "soup"),
    "чай": ("шай", "tea"), "кофе": ("кофе", "coffee"),
    "капучино": ("капучино", "cappuccino"), "латте": ("латте", "latte"),
    "курицей": ("тауық етімен", "chicken"), "курица": ("тауық еті", "chicken"),
    "говядиной": ("сиыр етімен", "beef"), "говядина": ("сиыр еті", "beef"),
    "сыром": ("ірімшікпен", "cheese"), "сыр": ("ірімшік", "cheese"),
    "острый": ("ащы", "spicy"), "неострый": ("ащы емес", "mild"),
    "бешбармак": ("бесбармақ", "beshbarmak"), "бесбармак": ("бесбармақ", "beshbarmak"),
    "куырдак": ("қуырдақ", "kuurdak"), "шницель": ("шницель", "schnitzel"),
    "лимонад": ("лимонад", "lemonade"), "айран": ("айран", "ayran"),
}
_RU_LAT = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюя",
                   ["a","b","v","g","d","e","e","zh","z","i","y","k","l","m","n","o","p","r","s","t","u","f","kh","ts","ch","sh","shch","","y","","e","yu","ya"]))
_RU_LAT.update(dict(zip("әғқңөұүһі", ["a","gh","q","ng","o","u","u","h","i"])))

CATEGORIES = {
    "Супы": ("Сорпалар", "Soups"), "Салаты": ("Салаттар", "Salads"),
    "Детское меню": ("Балалар мәзірі", "Children's menu"), "Комбо": ("Жиынтық", "Combo meals"),
    "Боулы": ("Боулдар", "Bowls"), "Основные блюда": ("Негізгі тағамдар", "Main dishes"),
    "Горячие блюда": ("Ыстық тағамдар", "Hot dishes"), "Роллы": ("Роллдар", "Rolls"),
    "Блюда на мангале": ("Мангал тағамдары", "Grilled dishes"), "Мангал": ("Мангал", "Grill"),
    "Пицца": ("Пицца", "Pizza"), "Паста": ("Паста", "Pasta"), "Кебабы": ("Кебабтар", "Kebabs"),
    "Бургеры и сэндвичи": ("Бургерлер мен сэндвичтер", "Burgers and sandwiches"),
    "Лагманы": ("Лағмандар", "Lagman"), "Завтраки": ("Таңғы ас", "Breakfast"),
}

def category_text(name, lang):
    return CATEGORIES[name][0 if lang == "kk" else 1] if name in CATEGORIES else display_food(name, lang)


def address_text(text, lang):
    if lang != "en":
        return text
    for source, target in {"пр.": "Ave.", "проспект": "Avenue", "ул.": "St.",
                           "улица": "Street", "д.": "No.", "этаж": "floor"}.items():
        text = text.replace(source, target)
    def transliterate(m):
        result = "".join(_RU_LAT.get(c.lower(), c) for c in m[0])
        return result.capitalize() if m[0][0].isupper() else result
    return re.sub(r"[А-Яа-яЁёӘәҒғҚқҢңӨөҰұҮүҺһІі]+", transliterate, text)


def display_food(name, lang):
    index = 0 if lang == "kk" else 1
    def word(m):
        w = m[0].lower()
        if w in FOOD:
            return FOOD[w][index]
        if lang == "en":
            return "".join(_RU_LAT.get(c, c) for c in w)
        return m[0]  # Preserve unknown official menu names.
    return re.sub(r"\s+", " ", re.sub(r"[А-Яа-яЁё]+", word, name)).strip()

REASON_TEXT = {
    "Стоимость блюд укладывается в бюджет; доставку рассчитаем при оформлении.": ("Тағам бағасы бюджетке сай; жеткізу құны рәсімдеу кезінде есептеледі.", "The dishes are within budget; delivery is calculated at checkout."),
    "Для позиций без отметки о числе гостей расчёт — одна единица на человека.": ("Адам саны көрсетілмеген тағамдар үшін әр адамға бір бірліктен есептелді.", "Items without a stated group size are counted as one unit per person."),
    "В подборе есть запрошенное блюдо.": ("Таңдауда сұралған тағам бар.", "The selection includes the requested dish."),
    "Позиции отмечены в меню как неострые, без примечаний об остром.": ("Мәзірде тағамдар ащы емес деп белгіленген, ащылық туралы ескерту жоқ.", "The menu marks these items as mild, with no spicy notes."),
    "Позиции отмечены в меню как острые.": ("Мәзірде тағамдар ащы деп белгіленген.", "The menu marks these items as spicy."),
    "Выбраны позиции из категорий салатов, супов или боулов.": ("Салат, сорпа немесе боул санатынан таңдалды.", "These items are from the salad, soup or bowl categories."),
    "Выбраны закуски или позиции для перекуса.": ("Тіскебасарға арналған тағамдар таңдалды.", "These items are listed as snacks or light bites."),
    "Выбраны позиции для завтрака.": ("Таңғы асқа арналған тағамдар таңдалды.", "These items are listed for breakfast."),
    "Выбраны основные блюда.": ("Негізгі тағамдар таңдалды.", "These are main dishes."),
    "Для уютного настроения выбраны знакомые блюда из меню.": ("Жайлы көңіл күйге таныс тағамдар таңдалды.", "Familiar comfort dishes were selected from the menu."),
    "В базе нет данных об атмосфере, поэтому подбор для свидания основан на меню.": ("Ортаның сипаты туралы дерек жоқ, сондықтан кездесу үшін мәзірге сүйендік.", "The database does not describe the atmosphere, so the date suggestions are based on the menu."),
    "Позиции находятся в детском меню.": ("Тағамдар балалар мәзірінде бар.", "These items are in the children's menu."),
    "Для ребёнка выбраны неострые позиции; состав уточните у оператора.": ("Балаға ащы емес тағамдар таңдалды; құрамын оператордан нақтылаңыз.", "Mild items were selected for the child; please check ingredients with the operator."),
    "В указанном составе молочные продукты не перечислены; полноту состава должен подтвердить оператор.": ("Көрсетілген құрамда сүт өнімдері аталмаған; толық құрамды оператор растауы керек.", "Dairy is not listed in the available ingredients; the operator must confirm the full ingredients."),
    "Сумма укладывается в бюджет.": ("Сома бюджетке сай.", "The total is within budget."),
}

def localize_options(text, lang):
    i = 0 if lang == "kk" else 1
    lines = []
    for line in text.splitlines():
        m = re.fullmatch(r"Вариант (\d+) — (.+?)\.", line)
        if m:
            lines.append((f"{m[1]}-нұсқа — " if lang == "kk" else f"Option {m[1]} — ") + m[2] + ".")
        elif line.startswith("Почему: "):
            reason = line[len("Почему: "):]
            reason = re.sub(r"В меню «(.+?)» относится к категории «(.+?)»\.",
                            lambda m: (f"«{display_food(m[1], lang)}» мәзірде «{category_text(m[2], lang)}» санатында. " if lang == "kk"
                                       else f"The menu lists “{display_food(m[1], lang)}” under “{category_text(m[2], lang)}”. "), reason)
            for source, pair in REASON_TEXT.items():
                reason = reason.replace(source, pair[i])
            reason = reason.replace("Кухня: ", "Асхана: " if lang == "kk" else "Cuisine: ")
            for source, pair in CUISINES.items():
                reason = reason.replace(source, pair[i])
            lines.append(("Неліктен: " if lang == "kk" else "Why: ") + reason)
        elif m := re.fullmatch(r"(\d+) × (.+?) — (.+?) за единицу, (.+?)\.", line):
            dish = display_food(m[2], lang)
            lines.append(f"{m[1]} × {dish} — {m[3]} " + (
                f"бірлігі, {m[4]}." if lang == "kk" else f"each, {m[4]}."))
        elif line.startswith("Итого: "):
            lines.append(("Барлығы: " if lang == "kk" else "Total: ") + line[len("Итого: "):])
        elif line == "Оформляем вариант 1? Для второго напишите 2.":
            lines.append("1-нұсқаға тапсырыс береміз бе? Екіншісі үшін 2 деп жазыңыз." if lang == "kk"
                         else "Shall we order option 1? Write 2 for the second option.")
        elif line == "Оформляем?":
            lines.append("Тапсырыс береміз бе?" if lang == "kk" else "Shall I place the order?")
        else:
            lines.append(line)
    return "\n".join(lines)


def localize(text, lang):
    if lang not in ("kk", "en"):
        return text
    if text.startswith("Вариант "):
        return localize_options(text, lang)
    i = 0 if lang == "kk" else 1
    if text in MESSAGES:
        return MESSAGES[text][i]
    for source, pair in MESSAGES.items():
        if text.startswith(source) and text[len(source):].strip().startswith(("Код ", "Код заказа:", "Код заявки:")):
            tail = re.search(r"[A-Za-z0-9_-]{22}", text[len(source):])
            return pair[i] + (("\nКод: " if lang == "kk" else "\nCode: ") + tail[0] if tail else "")
    m = re.fullmatch(r"Предлагаю (.+?) — (.+?)\.\n(\d+) × (.+?) — (.+?) за порцию\.\nИтого (.+?)\. Оформляем\?", text, re.S)
    if m:
        restaurant, cuisine, qty, dish, unit, total = m.groups()
        cuisine = CUISINES.get(cuisine, (cuisine, cuisine))[i]
        dish = display_food(dish, lang)
        if lang == "kk":
            return f"Ұсынысым — {restaurant}, {cuisine}.\n{qty} × {dish} — бір порциясы {unit}.\nБарлығы {total}. Тапсырыс береміз бе?"
        return f"I suggest {restaurant} — {cuisine}.\n{qty} × {dish} — {unit} per portion.\nTotal {total}. Shall I place the order?"
    m = re.fullmatch(r"Предлагаю (.+?)\.\n(.+?)\nИтого (.+?)\. Оформляем\?", text, re.S)
    if m:
        restaurant, lines, total = m.groups()
        def line(match):
            return f"{match[1]} × {display_food(match[2], lang)} — {match[3]}"
        lines = re.sub(r"(?m)^(\d+) × (.+?) — (.+)$", line, lines)
        return (f"Ұсынысым — {restaurant}.\n{lines}\nБарлығы {total}. Тапсырыс береміз бе?" if lang == "kk"
                else f"I suggest {restaurant}.\n{lines}\nTotal {total}. Shall I place the order?")
    m = re.fullmatch(r"Статус заявки: (.+?)\.", text)
    if m:
        status = STATUSES.get(m[1], ("тексерілуде", "being reviewed"))[i]
        return ("Өтінім мәртебесі: " if lang == "kk" else "Request status: ") + status + "."
    m = re.fullmatch(r"В каком заведении хотите столик\?\n(.+)", text, re.S)
    if m:
        return MESSAGES["В каком заведении хотите столик?"][i] + "\n" + m[1]
    m = re.fullmatch(r"Выберите адрес заведения\.\n(.+)", text, re.S)
    if m:
        return MESSAGES["Выберите адрес заведения."][i] + "\n" + m[1]
    m = re.fullmatch(r"Заведение работает (\d\d:\d\d–\d\d:\d\d)\. Укажите время в эти часы\.", text)
    if m:
        return (f"Мекеме {m[1]} аралығында жұмыс істейді. Осы уақытты таңдаңыз." if lang == "kk"
                else f"The restaurant is open {m[1]}. Please choose a time within those hours.")
    m = re.fullmatch(r"(?:На приготовление и доставку нужно минимум 60 минут\. Ближайшее время|К этому времени не успеем\. Ближайшее) (\d\d:\d\d)\. Укажите более позднее время\.", text)
    if m:
        return (f"Кемінде 60 минут қажет. Ең ерте уақыт {m[1]}. Кейінгі уақытты таңдаңыз." if lang == "kk"
                else f"We need at least 60 minutes. The earliest time is {m[1]}. Please choose a later time.")
    m = re.fullmatch(r"На какое время\? Минимум 60 минут, ближайшее (\d\d:\d\d)\. Можно написать время в формате 19:00\.", text)
    if m:
        return (f"Қай уақытқа? Кемінде 60 минут қажет, ең ерте уақыт {m[1]}. Мысалы, 19:00 деп жазыңыз." if lang == "kk"
                else f"What time would you like? The earliest is {m[1]}. Please use a format like 19:00.")
    m = re.fullmatch(r"Можно добавить (.+?) за (.+?)\. Итого будет (.+?)\. Добавить\?", text)
    if m:
        dish, cost, total = m.groups()
        dish = display_food(dish, lang)
        return (f"{dish} қосуға болады, бағасы {cost}. Барлығы {total}. Қосамыз ба?" if lang == "kk"
                else f"You can add {dish} for {cost}. The total would be {total}. Add it?")
    m = re.fullmatch(r"В бюджете не нашёл основных блюд на всех\. Например, (.+?) в (.+?) стоит (.+?), на (\d+) порций — (.+?)\. Изменим бюджет\?", text)
    if m:
        dish, restaurant, unit, qty, total = m.groups()
        dish = display_food(dish, lang)
        return (f"Бюджетке сай барлық адамға тағам табылмады. {restaurant}: {dish}, {unit}; {qty} порция — {total}. Бюджетті өзгертеміз бе?" if lang == "kk"
                else f"I couldn't find enough main dishes within budget. At {restaurant}, {dish} costs {unit}; {qty} portions cost {total}. Change the budget?")
    m = re.fullmatch(r"Заявка на столик\n(.+?)\n(.+?), гостей: (\d+)\. Передать оператору на подтверждение\?", text, re.S)
    if m:
        place, date, guests = m.groups()
        place = address_text(place, lang)
        return (f"Үстелге өтінім\n{place}\n{date}, адам саны: {guests}. Растау үшін операторға жіберейік пе?" if lang == "kk"
                else f"Table request\n{place}\n{date}, guests: {guests}. Send to the operator for confirmation?")
    if text.startswith("Статус заявки: "):
        return MESSAGES["Заявка с таким кодом не найдена."][i]
    # Catalog names and addresses are official data. Translate surrounding
    # checkout labels and cuisine descriptions while keeping those names intact.
    if "\n" in text and (text.startswith(tuple(CUISINE_NAMES)) or text.startswith("Заявка на столик") or "Блюда:" in text):
        replacements = {
            "Блюда:": ("Тағамдар:", "Dishes:"), "Самовывоз:": ("Өзі алып кету:", "Pickup:"),
            "Доставка бесплатно": ("Жеткізу тегін", "Free delivery"),
            "Доставка от": ("Жеткізу", "Delivery from"), "Ориентир от": ("Шамамен", "Estimate from"),
            "наличные": ("қолма-қол", "cash"), "карта": ("картамен", "card"),
            "Точную стоимость подтвердит оператор. Подтверждаете?": ("Нақты бағаны оператор растайды. Растайсыз ба?", "The operator will confirm the final price. Do you confirm?"),
        }
        for source, pair in {**CUISINES, **replacements}.items():
            text = text.replace(source, pair[i])
        text = re.sub(r"(?m)^(.+?) — ([\d ]+ ₸)$",
                      lambda m: f"{display_food(m[1], lang)} — {m[2]}", text)
        return address_text(text, lang)
    for source, pair in CUISINES.items():
        if source in text:
            text = text.replace(source, pair[i])
    if any(name in text for name in CUISINE_NAMES) and (" / " in text or "\n" in text or ": " in text or " — " in text):
        return address_text(text, lang)
    if text.startswith("Цена меню изменилась. Проверьте обновлённый итог.\n"):
        prefix = ("Мәзір бағасы өзгерді. Жаңа қорытындыны тексеріңіз.\n" if lang == "kk"
                  else "The menu price changed. Please review the new total.\n")
        return prefix + localize(text.split("\n", 1)[1], lang)
    if text.startswith("Заявка передана оператору. Столик будет забронирован после подтверждения заведения."):
        code = re.search(r"[A-Za-z0-9_-]{22}", text)
        return MESSAGES["Заявка передана оператору. Столик будет забронирован после подтверждения заведения."][i] + (
            ("\nКод: " if lang == "kk" else "\nCode: ") + code[0] if code else "")
    # Unrecognized responses should never leak a different UI language.
    if re.search(r"[А-Яа-яЁё]", text) and not any(name in text for name in CUISINE_NAMES):
        return ("Сұрауды нақтылай аласыз ба? Тағам, адам саны және бюджетті жазыңыз." if lang == "kk"
                else "Could you clarify your request? Please include the dish, group size and budget.")
    return text


CUISINE_NAMES = ("Taksim Fast Food", "Wok Point", "Friday", "NAN Cakes&Bakes", "AFSONA",
                 "Afsona Family", "Sarqyt", "Traveler's Coffee")

# Examples are selected from the question before it is translated.
HINTS = {
    "choice": (
        "Напишите «да» для первого варианта или «2» для второго.",
        "Бірінші нұсқа үшін «иә», екіншісі үшін «2» деп жазыңыз.",
        "Write “yes” for option 1 or “2” for option 2.",
    ),
    "group_budget": (
        "Напишите, например, «на 2 человека до 15 000 ₸».",
        "Мысалы, «2 адамға 15 000 ₸ дейін» деп жазыңыз.",
        "For example, write “for 2 people, up to 15,000 ₸”.",
    ),
    "group": (
        "Напишите, например, «на 2 человека».",
        "Мысалы, «2 адамға» деп жазыңыз.",
        "For example, write “for 2 people”.",
    ),
    "budget": (
        "Напишите, например, «до 15 000 ₸».",
        "Мысалы, «15 000 ₸ дейін» деп жазыңыз.",
        "For example, write “up to 15,000 ₸”.",
    ),
    "restaurant": (
        "Напишите название, например «AFSONA».",
        "Мысалы, «AFSONA» деп жазыңыз.",
        "For example, write “AFSONA”.",
    ),
    "cuisine": (
        "Напишите, например, «азиатская кухня».",
        "Мысалы, «азиялық асхана» деп жазыңыз.",
        "For example, write “Asian cuisine”.",
    ),
    "date": (
        "Напишите, например, «завтра» или «2027-01-15».",
        "Мысалы, «ертең» немесе «2027-01-15» деп жазыңыз.",
        "For example, write “tomorrow” or “2027-01-15”.",
    ),
    "time": (
        "Напишите время, например «19:00».",
        "Уақытты, мысалы, «19:00» деп жазыңыз.",
        "Enter a time, for example “19:00”.",
    ),
    "branch": (
        "Напишите номер из списка, например «1».",
        "Тізімдегі нөмірді, мысалы, «1» деп жазыңыз.",
        "Enter a number from the list, for example “1”.",
    ),
    "address": (
        "Для демо напишите, например, «Тестовая улица, 1».",
        "Демо үшін, мысалы, «Тестовая улица, 1» деп жазыңыз.",
        "For the demo, enter a fictional address such as “Test Street, 1”.",
    ),
    "method": (
        "Напишите «самовывоз» или «доставка».",
        "«Алып кету» немесе «жеткізу» деп жазыңыз.",
        "Write “pickup” or “delivery”.",
    ),
    "zone": (
        "Напишите «по городу» или «за город».",
        "«Қала ішінде» немесе «қала сыртына» деп жазыңыз.",
        "Write “in the city” or “outside the city”.",
    ),
    "payment": (
        "Напишите «картой» или «наличными».",
        "«Картамен» немесе «қолма-қол» деп жазыңыз.",
        "Write “card” or “cash”.",
    ),
    "confirm": (
        "Напишите «да» или «нет».",
        "«Иә» немесе «жоқ» деп жазыңыз.",
        "Write “yes” or “no”.",
    ),
    "code": (
        "Напишите «статус заказа» и код из сообщения.",
        "«Тапсырыс мәртебесі» және хабарламадағы кодты жазыңыз.",
        "Write “order status” followed by the code from your message.",
    ),
    "request": (
        "Напишите, например, «плов на 2 человека до 15 000 ₸».",
        "Мысалы, «2 адамға 15 000 ₸ дейін палау» деп жазыңыз.",
        "For example, write “pilaf for 2 people, up to 15,000 ₸”.",
    ),
}


def hint_kind(source):
    t = fold(source)
    if "оформляем вариант 1" in t:
        return "choice"
    if "бюджет" in t and "на сколько человек" in t:
        return "group_budget"
    if "на сколько человек" in t and any(x in t for x in ("сумм", "бюджет")):
        return "group_budget"
    if "какой бюджет" in t or "изменим бюджет" in t:
        return "budget"
    if "на сколько человек" in t or "на сколько гостей" in t or "число гостей" in t:
        return "group"
    if "в каком заведении" in t:
        return "restaurant"
    if "уточните ресторан" in t:
        return "cuisine"
    if "на какую дату" in t or "укажите дату" in t:
        return "date"
    if any(x in t for x in ("к какому времени", "на какое время", "ближайшее время", "ближайшее ", "новое время")):
        return "time"
    if "выберите адрес заведения" in t or "номер адреса" in t:
        return "branch"
    if "вымышленный адрес" in t or "адрес для демо" in t:
        return "address"
    if "самовывоз или доставка" in t:
        return "method"
    if "доставка по городу или за город" in t:
        return "zone"
    if "как оплатите" in t:
        return "payment"
    if "код заказа или бронирования" in t:
        return "code"
    if any(x in t for x in ("оформляем?", "оформляем или", "добавить?", "подтверждаете?", "на подтверждение?", "подтвердите заявку")):
        return "confirm"
    if "изменим кухню" in t:
        return "cuisine"
    if "напишите, что хотите поесть" in t or "уточните запрос" in t:
        return "request"
    return None


def with_hint(text, lang, source):
    kind = hint_kind(source)
    if not kind:
        return text
    index = {"ru": 0, "kk": 1, "en": 2}.get(lang, 0)
    return text.rstrip() + "\n\n" + HINTS[kind][index]
