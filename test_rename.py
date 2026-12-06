from rename import rename_name

tests = [
    ("🇩🇪 Германия", "vlessforu"),
    ("🇳🇱 Netherlands", "PizdukVPN"),
    ("🇷🇺 Russia", "vlessforu"),
    ("🇬🇧 United Kingdom", "PizdukVPN"),
    ("🇨🇿 Czechia", "vlessforu"),
    ("🇩🇰 Denmark", "PizdukVPN"),
    ("🇸🇬 Singapore", "vlessforu"),
    ("🇩🇪 Германия LTE", "vlessforu"),
    ("Сервер для обхода", "PizdukVPN"),
    ("Белые списки", "vlessforu"),
    ("⚡ Автовыбор", "PizdukVPN"),
]

for name, source in tests:
    print(name, "->", rename_name(name, source))
  
