import re

WORD = re.compile(r"[^\W\d_]+")
CONFIG_WORDS = frozenset(
    "конфиг конфига конфиги конфигурация конфигурацию ключ config configuration key "
    "конфіг конфіга конфігурацію konfig konfigni kalit kalitni "
    "конфигті конфигін кілт кілтті".split()
)
LINK_WORDS = frozenset("ссылка ссылку link посилання havola havolani сілтеме сілтемені".split())
VPN_WORDS = frozenset(
    "vpn впн подключения подключение connection підключення ulanish қосылу".split()
)
ASKING_WORDS = frozenset(
    "дай дайте скинь скиньте пришли пришлите отправь отправьте вышли вышлите покажи "
    "нужен нужна нужно хочу получить взять можно где мне мой моя мою для от на к и "
    "пожалуйста привет здравствуйте "
    "give send show get need want me my i a the to for where is please hi hello can have "
    "надішли надішліть скинути покажіть потрібен потрібна потрібно отримати взяти мені мій моє де "
    "будь ласка привіт "
    "menga mening ber bering yubor yuboring kerak qayerda iltimos salom uchun "
    "маған менің бер беріңіз жібер жіберіңіз керек қайда өтінемін сәлем үшін".split()
)


def asks_for_config(text: str) -> bool:
    words = set(WORD.findall(text.casefold().replace("ё", "е")))
    names_it = words & CONFIG_WORDS or (words & LINK_WORDS and words & VPN_WORDS)
    return bool(names_it) and words <= CONFIG_WORDS | LINK_WORDS | VPN_WORDS | ASKING_WORDS
