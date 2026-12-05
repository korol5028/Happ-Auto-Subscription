
import base64
import json
import re
import sys
from urllib.request import Request, urlopen
from urllib.parse import urlsplit, parse_qs, unquote

SOURCES = [
    "https://raw.githubusercontent.com/PizdukMod/PizdukVPN/refs/heads/main/Mixer",
    "https://sub.vlessfo.ru/vlessforu/working_configs.txt",
]

OUTPUT = "subscription.json"


def fetch(url):
    req = Request(url, headers={"User-Agent": "Happ-Auto-Subscription/1.0"})
    with urlopen(req, timeout=40) as response:
        raw = response.read()

    text = raw.decode("utf-8-sig", errors="replace")

    if "://" not in text:
        compact = re.sub(r"\s+", "", text)
        try:
            decoded = base64.b64decode(
                compact + "=" * (-len(compact) % 4)
            ).decode("utf-8-sig", errors="replace")
            if "://" in decoded:
                return decoded
        except Exception:
            pass

    return text


def extract(text):
    found = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith((
            "vless://", "vmess://", "trojan://", "ss://"
        )):
            found.append(line)
    return found


def parse_config(link):
    if link.startswith("vmess://"):
        raw = link[8:].split("#")[0]
        data = json.loads(
            base64.urlsafe_b64decode(
                raw + "=" * (-len(raw) % 4)
            )
        )
        host = data["add"]
        port = int(data["port"])
        tag = unquote(urlsplit(link).fragment) or host

        outbound = {
            "tag": "proxy",
            "protocol": "vmess",
            "settings": {
                "vnext": [{
                    "address": host,
                    "port": port,
                    "users": [{
                        "id": data["id"],
                        "alterId": int(data.get("aid", 0)),
                        "security": data.get("scy", "auto")
                    }]
                }]
            },
            "streamSettings": {
                "network": data.get("net", "tcp"),
                "security": data.get("tls", "none")
            }
        }

        return tag, outbound

    u = urlsplit(link)
    query = parse_qs(u.query)
    tag = unquote(u.fragment) or u.hostname or "Server"
    host = u.hostname
    port = u.port

    if not host or not port:
        raise ValueError("Нет адреса или порта")

    if u.scheme == "vless":
        user = unquote(u.username or "")
        outbound = {
            "tag": "proxy",
            "protocol": "vless",
            "settings": {
                "vnext": [{
                    "address": host,
                    "port": port,
                    "users": [{
                        "id": user,
                        "encryption": query.get("encryption", ["none"])[0],
                        "flow": query.get("flow", [""])[0]
                    }]
                }]
            }
        }

    elif u.scheme == "trojan":
        outbound = {
            "tag": "proxy",
            "protocol": "trojan",
            "settings": {
                "servers": [{
                    "address": host,
                    "port": port,
                    "password": unquote(u.username or "")
                }]
            }
        }

    elif u.scheme == "ss":
        raw = link[5:].split("#")[0].split("?")[0]
        raw = raw.split("@")[0]
        try:
            decoded = base64.urlsafe_b64decode(
                raw + "=" * (-len(raw) % 4)
            ).decode()
            method, password = decoded.split(":", 1)
        except Exception:
            raise ValueError("Неподдерживаемый формат SS")

        outbound = {
            "tag": "proxy",
            "protocol": "shadowsocks",
            "settings": {
                "servers": [{
                    "address": host,
                    "port": port,
                    "method": method,
                    "password": password
                }]
            }
        }

    else:
        raise ValueError("Неподдерживаемый протокол")

    network = query.get("type", ["tcp"])[0]
    security = query.get("security", ["none"])[0]

    stream = {
        "network": network,
        "security": security
    }

    if security == "tls":
        stream["tlsSettings"] = {
            "serverName": query.get("sni", [host])[0],
            "allowInsecure": False
        }

    if security == "reality":
        stream["security"] = "reality"
        stream["realitySettings"] = {
            "serverName": query.get("sni", [host])[0],
            "fingerprint": query.get("fp", ["chrome"])[0],
            "publicKey": query.get("pbk", [""])[0],
            "shortId": query.get("sid", [""])[0,
            "spiderX": query.get("spx", ["/"])[0]
        }

    if network == "ws":
        stream["wsSettings"] = {
            "path": query.get("path", ["/"])[0],
            "headers": {
                "Host": query.get("host", [""])[0]
            }
        }

    if network == "grpc":
        stream["grpcSettings"] = {
            "serviceName": query.get("serviceName", [""])[0]
        }

    outbound["streamSettings"] = stream
    return tag, outbound


def make_profile(name, outbound):
    return {
        "remarks": name,
        "log": {"loglevel": "warning"},
        "inbounds": [],
        "outbounds": [
            outbound,
            {"tag": "direct", "protocol": "freedom"},
            {"tag": "block", "protocol": "blackhole"}
        ],
        "routing": {"rules": []}
    }


def main():
    configs = []
    errors = []
    seen = set()

    for source in SOURCES:
        try:
            links = extract(fetch(source))
            print(f"Получено ссылок: {len(links)}")

            for link in links:
                try:
                    tag, outbound = parse_config(link)
                    key = json.dumps(outbound, sort_keys=True)

                    if key in seen:
                        continue

                    seen.add(key)
                    configs.append((tag, outbound))

                except Exception as exc:
                    errors.append(str(exc))

        except Exception as exc:
            print(f"Ошибка источника: {exc}", file=sys.stderr)

    if not configs:
        raise SystemExit("Не найдено поддерживаемых серверов.")

    tags = []
    outbounds = []

    for index, (name, outbound) in enumerate(configs, 1):
        tag = f"server-{index}"
        outbound["tag"] = tag
        tags.append(tag)
        outbounds.append(outbound)

    auto = {
        "remarks": "⚡ Автовыбор",
        "log": {"loglevel": "warning"},
        "inbounds": [],
        "outbounds": outbounds + [
            {"tag": "direct", "protocol": "freedom"},
            {"tag": "block", "protocol": "blackhole"}
        ],
        "observatory": {
            "subjectSelector": tags,
            "probeURL": "https://www.gstatic.com/generate_204",
            "probeInterval": "30s",
            "enableConcurrency": True
        },
        "routing": {
            "domainStrategy": "AsIs",
            "balancers": [{
                "tag": "auto",
                "selector": tags,
                "strategy": {"type": "leastPing"}
            }],
            "rules": [{
                "type": "field",
                "network": "tcp,udp",
                "balancerTag": "auto"
            }]
        }
    }

    result = [
        make_profile(name, dict(outbound))
        for name, outbound in configs
    ]

    result.insert(0, auto)

    with open(OUTPUT, "w", encoding="utf-8") as file:
        json.dump(result, file, ensure_ascii=False, indent=2)

    print(f"Обычных серверов: {len(configs)}")
    print("Добавлен общий автовыбор.")
    print(f"Создан файл: {OUTPUT}")
    print(f"Ошибок разбора: {len(errors)}")


if __name__ == "__main__":
    main()
        
