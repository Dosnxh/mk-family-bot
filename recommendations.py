"""Menu-grounded, offline restaurant and meal planning."""
import math
import re


def fold(text):
    return (text or "").lower().replace("ё", "е")


def money(value):
    return f"{value:,}".replace(",", " ") + " ₸"


DAIRY = re.compile(r"молок|молоч|сыр|сливк|сливоч|сметан|творог|кефир|йогурт|масло слив|лактоз|казеин|майонез|соус")
MAIN = re.compile(r"основн|горячие блюда|комбо|мангал|кебаб|пицц|пиде|бургер|донер|дурум|вок|паста|лагман|плов|боул|детское меню|сэндвич|блюда на компанию|ролл|японская кухня|турецкая кухня|блюда из печи|чикен|шницел|манты")
LIGHT = re.compile(r"салат|суп|боул")
SNACK = re.compile(r"закуск|снек|сэндвич|выпеч|круассан|наггетс")
BREAKFAST = re.compile(r"завтрак|брекфест|омлет|сырники|каша")
SIDES = re.compile(r"напит|десерт|выпеч|гарнир|соус|хлеб|сладк|пахлав|гренки к ")
COMFORT = re.compile(r"суп|паста|плов|пицц|завтрак|омлет|каша")


def preferences(text):
    t = fold(text)
    result = {}
    if re.search(r"без\s+(?:молоч\w*|молок\w*|лактоз\w*)", t):
        result["dairy"] = True
    if re.search(r"детск|для детей|ребенк|ребятам|для ребенка", t):
        result.update(child=True, mild=True)
    if re.search(r"легк(?:ое|ий|ая|ую)|поменьше калори|салат", t):
        result["mood"] = "light"
    elif re.search(r"перекус|закуск|снек", t):
        result["mood"] = "snack"
    elif re.search(r"завтрак|утренн", t):
        result["mood"] = "breakfast"
    elif re.search(r"сытн|плотн|посытнее", t):
        result["mood"] = "hearty"
    elif re.search(r"уютн|комфортн|утешительн", t):
        result["mood"] = "comfort"
    if re.search(r"романтическ|свидан", t):
        result["occasion"] = "date"
    return result


def servings(item):
    # Only explicit sharing information in the menu changes the default.
    name = fold(item["name"])
    for word, n in (("двоих", 2), ("троих", 3), ("четверых", 4), ("одного", 1)):
        if "на " + word in name:
            return n
    match = re.search(r"на\s+(\d{1,2})(?:\s*[-–]\s*\d+)?\s*(?:х\b|человек|персон|гост)", name)
    if match:
        return max(1, min(30, int(match[1])))
    match = re.search(r"на компанию от\s+(\d{1,2})\s+человек", name)
    return max(1, min(30, int(match[1]))) if match else 1


def item_score(item, state):
    name = fold(item["name"])
    cat = fold(item.get("category"))
    composition = fold(item.get("composition"))
    description = fold(item.get("description"))
    if not item.get("active", True) or item.get("price_kzt", 0) <= 0:
        return None
    if state.get("dish") and state["dish"] not in name:
        return None
    if state.get("qualifier") and state["qualifier"] not in name:
        return None
    if state.get("protein") and not re.search(state["protein"], name + " " + composition):
        return None
    if state.get("mild") and (item.get("spiciness") != "неострое" or item.get("spiciness_note")):
        return None
    if state.get("hot") and item.get("spiciness") != "острое":
        return None
    if state.get("dairy"):
        # The catalog rarely has full ingredients. Unknown or ambiguous sauces
        # are excluded, and every remaining candidate still needs verification.
        if not composition or DAIRY.search(name + " " + composition + " " + description):
            return None
    mood = state.get("mood")
    if state.get("child") and "детск" not in cat:
        return None
    if mood == "light" and not LIGHT.search(cat):
        return None
    matcher = {"light": LIGHT, "snack": SNACK, "breakfast": BREAKFAST, "hearty": MAIN, "comfort": COMFORT}.get(mood)
    if matcher and not matcher.search(cat + " " + name):
        return None
    if not state.get("dish") and mood in (None, "light", "hearty", "comfort") and SIDES.search(cat + " " + name):
        return None
    if not state.get("dish") and not matcher and not MAIN.search(cat + " " + name):
        return None
    if not state.get("dish") and not mood and not state.get("child") and (SIDES.search(cat + " " + name) or BREAKFAST.search(name)):
        return None
    score = 2.0
    if state.get("child") and "детск" in cat:
        score += 2
    if "комбо" in cat or "на компанию" in name:
        score += .25
    if composition:
        score += .1
    score += min(item.get("_demand", 0), 100) / 500
    return score


def plan(state, menu, restaurants, candidates):
    people, budget = state["people"], state["budget"]
    options = []
    for restaurant in candidates:
        ranked = []
        for item in menu:
            if item["restaurant"] != restaurant:
                continue
            score = item_score(item, state)
            if score is None:
                continue
            cover = servings(item)
            if item["price_kzt"] <= budget:
                ranked.append((item, cover, score))
        if not ranked:
            continue
        # Keep both inexpensive and high-scoring candidates for the small
        # two-dish search.
        ranked.sort(key=lambda x: (-x[2], x[0]["price_kzt"] / x[1], x[0]["id"]))
        cheap = sorted(ranked, key=lambda x: (x[0]["price_kzt"] / x[1], -x[2]))[:8]
        pool = list({x[0]["id"]: x for x in ranked[:20] + cheap}.values())
        best = None
        def consider(parts):
            nonlocal best
            total = sum(item["price_kzt"] * qty for item, qty, _, _ in parts)
            coverage = sum(cover * qty for _, qty, cover, _ in parts)
            if total > budget or coverage < people:
                return
            remaining = people
            quality = 0
            for _, qty, cover, score in sorted(parts, key=lambda part: -part[3]):
                used = min(cover * qty, remaining)
                quality += score * used
                remaining -= used
            quality = quality / people + (.08 if len(parts) == 2 else 0)
            quality -= .2 * max(0, coverage - people)
            quality -= .1 * total / budget
            key = (quality, -total)
            if best is None or key > best[0]:
                best = (key, parts, total)
        for item, cover, score in pool:
            consider([(item, math.ceil(people / cover), cover, score)])
        for n, (a, ac, av) in enumerate(pool):
            for b, bc, bv in pool[n+1:]:
                for aq in range(1, math.ceil(people / ac)):
                    bq = math.ceil(max(0, people - aq * ac) / bc)
                    if bq:
                        consider([(a, aq, ac, av), (b, bq, bc, bv)])
        if best:
            key, parts, total = best
            options.append({"restaurant": restaurant, "items": [(m["id"], q) for m, q, _, _ in parts],
                            "total": total, "score": key[0]})
    options.sort(key=lambda x: (candidates.index(x["restaurant"]) if state.get("restaurants") else 0,
                                -x["score"], x["total"], candidates.index(x["restaurant"])))
    return options[:2]


def reasons(state, option, restaurants, by_id):
    restaurant = option["restaurant"]
    result = ["Кухня: " + restaurants[restaurant]["cuisine"] + "."]
    first = by_id[option["items"][0][0]]
    result.append(f"В меню «{first['name']}» относится к категории «{first['category']}».")
    if state.get("dish"):
        result.append("В подборе есть запрошенное блюдо.")
    if state.get("mild"):
        result.append("Позиции отмечены в меню как неострые, без примечаний об остром.")
    if state.get("hot"):
        result.append("Позиции отмечены в меню как острые.")
    mood = state.get("mood")
    if mood:
        result.append({"light":"Выбраны позиции из категорий салатов, супов или боулов.",
                       "snack":"Выбраны закуски или позиции для перекуса.",
                       "breakfast":"Выбраны позиции для завтрака.",
                       "hearty":"Выбраны основные блюда.",
                       "comfort":"Для уютного настроения выбраны знакомые блюда из меню."}[mood])
    if state.get("occasion") == "date":
        result.append("В базе нет данных об атмосфере, поэтому подбор для свидания основан на меню.")
    if state.get("child"):
        if all("детск" in fold(by_id[i].get("category")) for i, _ in option["items"]):
            result.append("Позиции находятся в детском меню.")
        else:
            result.append("Для ребёнка выбраны неострые позиции; состав уточните у оператора.")
    if state.get("dairy"):
        result.append("В указанном составе молочные продукты не перечислены; полноту состава должен подтвердить оператор.")
    result.append("Для позиций без отметки о числе гостей расчёт — одна единица на человека.")
    result.append("Стоимость блюд укладывается в бюджет; доставку рассчитаем при оформлении.")
    return result


def render(options, state, restaurants, by_id, start=1):
    blocks = []
    for index, option in enumerate(options, start):
        lines = [f"Вариант {index} — {option['restaurant']}.",
                 "Почему: " + " ".join(reasons(state, option, restaurants, by_id))]
        for item_id, qty in option["items"]:
            item = by_id[item_id]
            lines.append(f"{qty} × {item['name']} [{item_id}] — {money(item['price_kzt'])} за единицу, {money(item['price_kzt'] * qty)}.")
        lines.append("Итого: " + money(option["total"]) + ".")
        blocks.append("\n".join(lines))
    prompt = "Оформляем вариант 1? Для второго напишите 2." if len(options) > 1 else "Оформляем?"
    return "\n\n".join(blocks) + "\n\n" + prompt
