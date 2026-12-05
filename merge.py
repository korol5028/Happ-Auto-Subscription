import base64
import copy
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


def decode_base64(value):
    value = value.strip()
    value += "=" * (-len(value) % 4)

    try:
        return base64.urlsafe_b64decode(value).decode("utf-8-sig")
    except Exception:
        return base64.b64decode(value).decode("utf-8-sig")


def fetch(url):
    request = Request(
        url,
        headers={"User-Agent": "Happ-Auto-Subscription/1.0"}
    )

    with urlopen(request, timeout=40) as response:
        text = response.read().decode(
            "utf-8-sig",
            errors="replace"
        )

    if "://" not in text:
        compact = re.sub(r"\s+", "", text)

        try:
            decoded = decode_base64(compact)
            if "://" in decoded:
                return decoded
        except Exception:
            pass

    return text


def extract(text):
    pattern = re.compile(
        r"(?:vless|vmess|trojan|ss)://[^\s\"'<>]+",
        re.IGNORECASE
    )

    return [
        match.group(0).strip()
        for match in pattern.finditer(text)
    ]


def get_query_value(query, key, default=""):
    values = query.get(key, [default])
    return unquote(values[0]) if values else default


def make_stream_settings(network, security, query, host):
    stream = {
        "network": network or "tcp",
        "security": security or "none"
    }

    if security == "tls":
        tls_settings = {
            "serverName": get_query_value(query, "sni", host),
            "allowInsecure": False
        }

        fingerprint = get_query_value(query, "fp")
        if fingerprint:
            tls_settings["fingerprint"] = fingerprint

        alpn = get_query_value(query, "alpn")
        if alpn:
            tls_settings["alpn"] = alpn.split(",")

        stream["tlsSettings"] = tls_settings

    elif security == "reality":
        stream["realitySettings"] = {
            "serverName": get_query_value(query, "sni", host),
            "fingerprint": get_query_value(
                query, "fp", "chrome"
            ),
            "publicKey": get_query_value(query, "pbk"),
            "shortId": get_query_value(query, "sid"),
            "spiderX": get_query_value(query, "spx", "/")
        }

    if network == "ws":
        headers = {}
        ws_host = get_query_value(query, "host")

        if ws_host:
            headers["Host"] = ws_host

        stream["wsSettings"] = {
            "path": get_query_value(query, "path", "/"),
            "headers": headers
        }

    elif network == "grpc":
        stream["grpcSettings"] = {
            "serviceName": get_query_value(
                query, "serviceName"
            ) or get_query_value(query, "service_name"),
            "multiMode": get_query_value(
                query, "mode"
            ) == "multi"
        }

    elif network == "tcp":
        header_type = get_query_value(query, "headerType")

        if header_type and header_type != "none":
            stream["tcpSettings"] = {
                "header": {
                    "type": header_type
                }
            }

    elif network == "http":
        stream["httpSettings"] = {
            "path": get_query_value(query, "path", "/"),
            "host": [
                get_query_value(query, "host", host)
            ]
        }

    return stream


def parse_vmess(link):
    raw = link[len("vmess://"):].split("#")[0]
    data = json.loads(decode_base64(raw))

    host = data["add"]
    port = int(data["port"])
    name = unquote(urlsplit(link).fragment) or data.get("ps") or host

    user = {
        "id": data["id"],
        "alterId": int(data.get("aid", 0)),
        "security": data.get("scy", "auto")
    }

    outbound = {
        "tag": "proxy",
        "protocol": "vmess",
        "settings": {
            "vnext": [{
                "address": host,
                "port": port,
                "users": [user]
            }]
        }
    }

    query = {
        "sni": [data.get("sni", host)],
        "fp": [data.get("fp", "chrome")],
        "host": [data.get("host", "")],
        "path": [data.get("path", "/")],
        "serviceName": [data.get("path", "")],
        "security": [data.get("tls", "none")]
    }

    network = data.get("net", "tcp")
    security = data.get("tls", "none")

    outbound["streamSettings"] = make_stream_settings(
        network,
        security,
        query,
        host
    )

    return name, outbound


def parse_shadowsocks(link):
    raw_link = link[5:].split("#")[0].split("?")[0]
    parsed = urlsplit(link)

    if parsed.hostname and parsed.port:
        host = parsed.hostname
        port = parsed.port
        user_info = parsed.username or ""

        try:
            decoded = decode_base64(user_info)
            method, password = decoded.split(":", 1)
        except Exception:
            method, separator, password = user_info.partition(":")
            if not separator:
                raise ValueError("Неверный формат Shadowsocks")
    else:
        raw = raw_link.split("@")[0]
        decoded = decode_base64(raw)

        credentials, separator, address = decoded.rpartition("@")
        if not separator:
            raise ValueError("Неверный формат Shadowsocks")

        method, separator, password = credentials.partition(":")
        if not separator:
            raise ValueError("Не найден пароль Shadowsocks")

        address_parts = address.rsplit(":", 1)
        if len(address_parts) != 2:
            raise ValueError("Не найден адрес Shadowsocks")

        host = address_parts[0].strip("[]")
        port = int(address_parts[1])

    name = unquote(parsed.fragment) or host

    outbound = {
        "tag": "proxy",
        "protocol": "shadowsocks",
        "settings": {
            "servers": [{
                "address": host,
                "port": int(port),
                "method": method,
                "password": password
            }]
        }
    }

    return name, outbound


def parse_config(link):
    if link.startswith("vmess://"):
        return parse_vmess(link)

    if link.startswith("ss://"):
        return parse_shadowsocks(link)

    parsed = urlsplit(link)
    query = parse_qs(parsed.query)

    host = parsed.hostname
    port = parsed.port

    if not host or not port:
        raise ValueError("Нет адреса или порта")

    name = unquote(parsed.fragment) or host
    password = unquote(parsed.username or "")

    if parsed.scheme == "vless":
        user = {
            "id": password,
            "encryption": get_query_value(
                query, "encryption", "none"
            )
        }

        flow = get_query_value(query, "flow")
        if flow:
            user["flow"] = flow

        outbound = {
            "tag": "proxy",
            "protocol": "vless",
            "settings": {
                "vnext": [{
                    "address": host,
                    "port": port,
                    "users": [user]
                }]
            }
        }

    elif parsed.scheme == "trojan":
        outbound = {
            "tag": "proxy",
            "protocol": "trojan",
            "settings": {
                "servers": [{
                    "address": host,
                    "port": port,
                    "password": password
                }]
            }
        }

    else:
        raise ValueError(
            "Неподдерживаемый протокол: " + parsed.scheme
        )

    network = get_query_value(query, "type", "tcp")
    security = get_query_value(query, "security", "none")

    outbound["streamSettings"] = make_stream_settings(
        network,
        security,
        query,
        host
    )

    return name, outbound


def make_base_profile(name, outbound):
    return {
        "api": {
            "listen": "[::1]:10085",
            "services": ["StatsService"],
            "tag": "api"
        },
        "dns": {
            "hosts": {
                "domain:googleapis.cn": "googleapis.com"
            },
            "queryStrategy": "UseIP",
            "servers": [
                "1.1.1.1",
                {
                    "address": "1.1.1.1",
                    "domains": [],
                    "port": 53
                },
                {
                    "address": "8.8.8.8",
                    "domains": [],
                    "port": 53
                }
            ]
        },
        "inbounds": [{
            "listen": "127.0.0.1",
            "port": 10808,
            "protocol": "socks",
            "settings": {
                "auth": "noauth",
                "udp": True,
                "userLevel": 8
            },
            "sniffing": {
                "destOverride": [
                    "http",
                    "tls",
                    "quic"
                ],
                "enabled": True
            },
            "tag": "socks"
        }],
        "log": {
            "dnsLog": True,
            "loglevel": "warning"
        },
        "outbounds": [
            outbound,
            {
                "tag": "direct",
                "protocol": "freedom"
            },
            {
                "tag": "block",
                "protocol": "blackhole"
            }
        ],
        "policy": {
            "levels": {
                "8": {
                    "connIdle": 300,
                    "downlinkOnly": 1,
                    "handshake": 4,
                    "uplinkOnly": 1
                }
            },
            "system": {
                "statsOutboundUplink": True,
                "statsOutboundDownlink": True
            }
        },
        "remarks": name,
        "routing": {
            "domainStrategy": "IPIfNonMatch",
            "rules": [
                {
                    "ip": ["1.1.1.1"],
                    "outboundTag": "proxy",
                    "port": "53"
                },
                {
                    "ip": ["8.8.8.8"],
                    "outboundTag": "direct",
                    "port": "53"
                },
                {
                    "ip": [
                        "10.0.0.0/8",
                        "172.16.0.0/12",
                        "192.168.0.0/16",
                        "169.254.0.0/16",
                        "224.0.0.0/4",
                        "255.255.255.255"
                    ],
                    "outboundTag": "direct"
                }
            ]
        },
        "stats": {}
    }


def make_auto_profile(configs):
    tags = []

    outbounds = []

    for index, (name, original) in enumerate(configs, 1):
        outbound = copy.deepcopy(original)
        tag = f"proxy-{index}"
        outbound["tag"] = tag

        tags.append(tag)
        outbounds.append(outbound)

    profile = make_base_profile(
        "⚡ Автовыбор",
        outbounds[0]
    )

    profile["outbounds"] = outbounds + [
        {
            "tag": "direct",
            "protocol": "freedom"
        },
        {
            "tag": "block",
            "protocol": "blackhole"
        }
    ]

    profile["observatory"] = {
        "subjectSelector": tags,
        "probeURL": "https://www.gstatic.com/generate_204",
        "probeInterval": "30s",
        "enableConcurrency": True
    }

    profile["routing"] = {
        "domainStrategy": "IPIfNonMatch",
        "balancers": [{
            "tag": "auto",
            "selector": tags,
            "strategy": {
                "type": "leastPing"
            }
        }],
        "rules": [
            {
                "ip": ["1.1.1.1"],
                "outboundTag": "direct",
                "port": "53"
            },
            {
                "ip": ["8.8.8.8"],
                "outboundTag": "direct",
                "port": "53"
            },
            {
                "type": "field",
                "network": "tcp,udp",
                "balancerTag": "auto"
            }
        ]
    }

    return profile


def main():
    configs = []
    errors = []
    seen = set()

    for source in SOURCES:
        try:
            text = fetch(source)
            links = extract(text)

            print(
                f"Источник: {source}\n"
                f"Получено ссылок: {len(links)}"
            )

            for link in links:
                try:
                    name, outbound = parse_config(link)

                    key = json.dumps(
                        outbound,
                        sort_keys=True,
                        ensure_ascii=False
                    )

                    if key in seen:
                        continue

                    seen.add(key)
                    configs.append((name, outbound))

                except Exception as error:
                    errors.append(
                        f"{link[:70]}: {error}"
                    )

        except Exception as error:
            print(
                f"Ошибка источника {source}: {error}",
                file=sys.stderr
            )

    if not configs:
        raise SystemExit(
            "Не найдено поддерживаемых конфигураций."
        )

    result = []

    result.append(make_auto_profile(configs))

    for name, outbound in configs:
        profile = make_base_profile(
            name,
            copy.deepcopy(outbound)
        )
        result.append(profile)

    with open(OUTPUT, "w", encoding="utf-8") as file:
        json.dump(
            result,
            file,
            ensure_ascii=False,
            indent=2
        )

    print("--------------------------------")
    print(f"Обычных серверов: {len(configs)}")
    print("Добавлен профиль: ⚡ Автовыбор")
    print(f"Всего профилей: {len(result)}")
    print(f"Ошибок разбора: {len(errors)}")
    print(f"Создан файл: {OUTPUT}")

    if errors:
        print("\nПервые ошибки:")
        for error in errors[:10]:
            print("-", error)


if __name__ == "__main__":
    main()
            
