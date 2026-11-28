"""Агент ИБ и нефункциональных требований: опасные решения и отсутствующие NFR/ИБ-требования."""
from __future__ import annotations

import re

from ..models import Criterion as C
from ..textutil import norm
from .base import Agent

NEG = r"\bне\s+(долж\w*\s+)?(хран|сохран|запис|логир|передава)|запрещ|не допуска|недопустим"


def _cvv(t):
    return (re.search(r"\bcvv|\bcvc|код\w* безопасност\w* карт", t) and re.search(r"хран|сохран|запомин|запис", t)
            and not re.search(NEG, t))


def _pan_log(t):
    return (re.search(r"логир|журнал|\bлог\b|в лог", t) and re.search(r"номер\w* карт|\bpan\b|\bcvv", t)
            and not re.search(NEG + r"|маскир|токен|скрыт|последни\w* 4|первы\w* 6", t))


def _plain_pwd(t):
    return re.search(r"парол", t) and re.search(r"открыт\w* вид|plain\s?text|без шифрован|в явном виде|незашифрован|обратим", t)


def _admin_no_mfa(t):
    return (re.search(r"администрат|сотрудник|привилегирован", t) and re.search(r"логин|парол", t)
            and not re.search(r"двухфактор|\b2fa\b|\bmfa\b|многофактор|одноразов|\botp\b|токен", t))


INSECURE = [
    (_cvv, "critical", "Хранение CVV/CVC после авторизации запрещено.",
     "Исключите хранение CVV/CVC; для повторных платежей используйте токенизацию у эквайера/НСПК.", "PCI DSS v4.0, Req. 3.3.1"),
    (_pan_log, "critical", "В журналы пишется номер карты без маскирования.",
     "Логируйте только маскированный PAN (первые 6 и последние 4 цифры) или токен.", "PCI DSS v4.0, Req. 3.4.1; 10.2"),
    (_plain_pwd, "critical", "Пароли хранятся в открытом (обратимом) виде.",
     "Храните только стойкий адаптивный хеш с солью (Argon2id/bcrypt); восстановление — через сброс пароля.", "OWASP ASVS V2.4; ГОСТ Р 57580.1"),
    (lambda t: re.search(r"\bmd5\b|\bsha-?1\b|\bdes\b|\brc4\b", t), "high",
     "Используется криптографически нестойкий алгоритм (MD5/SHA-1/DES/RC4).",
     "Используйте ГОСТ Р 34.11-2012 / ГОСТ Р 34.10-2012 либо SHA-256+/HMAC и ECDSA/RSA-PSS.", "683-П; OWASP ASVS V6"),
    (lambda t: re.search(r"tls\s*v?1\.[01]\b|\bssl\s*v?[23]?\b", t), "high",
     "Используется устаревшая версия протокола (SSL / TLS 1.0–1.1).", "Требуйте TLS 1.2+ (рекомендуется 1.3).", "PCI DSS v4.0, Req. 4.2.1"),
    (lambda t: re.search(r"http://|\bhttp\b(?![s\-]| ?(код|статус))", t), "high",
     "Взаимодействие по незащищённому протоколу HTTP.", "Используйте HTTPS (TLS 1.2+) и mTLS для межсистемного обмена.", "PCI DSS v4.0, Req. 4.2.1"),
    (lambda t: re.search(r"отключ\w*[^.]{0,30}(провер\w* )?(сертификат|ssl|tls)", t), "high",
     "Отключение проверки сертификатов.", "Проверка сертификатов обязательна; используйте certificate pinning в мобильном приложении.", "OWASP MASVS-NETWORK"),
    (lambda t: re.search(r"(ключ|токен|парол|секрет)\w*[^.]{0,30}(в коде|в исходн|захардкож|в конфиг\w* в открыт)", t), "high",
     "Секреты хранятся в коде/конфигурации в открытом виде.", "Используйте хранилище секретов (HSM/Vault), ротацию ключей.", "OWASP ASVS V2.10; ГОСТ Р 57580.1"),
    (_admin_no_mfa, "high", "Привилегированный доступ сотрудников только по логину и паролю (без MFA).",
     "Требуйте многофакторную аутентификацию для доступа к административным интерфейсам.", "PCI DSS v4.0, Req. 8.4; ГОСТ Р 57580.1"),
]

# (ключ, название, шаблон, важность, критерий)
REQUIRED = [
    ("nfr-performance", "Производительность (TPS/RPS, пиковая нагрузка)", r"\btps\b|\brps\b|в секунду|пропускн|нагрузк", "high", C.NFR),
    ("nfr-latency", "Время отклика (с перцентилями)", r"врем\w* (ответа|отклика)|latency", "high", C.NFR),
    ("nfr-availability", "Доступность / SLA", r"доступност|\bsla\b|uptime", "high", C.NFR),
    ("nfr-rto", "Восстановление после сбоев (RTO/RPO)", r"\brto\b|\brpo\b|восстановлен\w* (после|работоспособ)|аварийн\w* восстановлен|disaster", "high", C.NFR),
    ("nfr-monitoring", "Мониторинг и алертинг", r"мониторинг|алерт|метрик", "medium", C.NFR),
    ("nfr-backup", "Резервное копирование", r"резервн\w* копи|бэкап|backup", "medium", C.NFR),
    ("nfr-scalability", "Масштабируемость", r"масштабир", "low", C.NFR),
    ("sec-tls", "Шифрование данных при передаче (TLS 1.2+)", r"\btls\b|https|шифрован\w* (канал|при передач|трафик)", "high", C.SECURITY),
    ("sec-at-rest", "Шифрование данных при хранении", r"шифрован\w* (при хранени|данных в|на диск|бд|баз)|at rest|\baes\b|гост р 34\.12", "high", C.SECURITY),
    ("sec-mfa", "Многофакторная аутентификация", r"двухфактор|\b2fa\b|\bmfa\b|многофактор|одноразов\w* код|\botp\b", "high", C.SECURITY),
    ("sec-rbac", "Ролевая модель и разграничение доступа", r"ролев|\bрол(ь|и|ей|ям)\b|\brbac\b|разграничен\w* доступ|доступ\w*[^.]{0,30}разграничива|прав\w* доступ|полномочи", "high", C.SECURITY),
    ("sec-audit", "Журналирование событий", r"журнал|аудит|логир|регистрац\w* событ", "high", C.SECURITY),
    ("sec-bruteforce", "Защита от перебора (ограничение попыток / rate limiting)", r"rate.?limit|огранич\w* (числа|количества|частоты)|блокир\w* после|перебор|попыт", "medium", C.SECURITY),
    ("sec-owasp", "Защита от уязвимостей OWASP Top 10 / валидация входных данных", r"owasp|инъекц|\bxss\b|csrf|валидац", "medium", C.SECURITY),
    ("sec-antifraud", "Антифрод-контроль операций", r"антифрод|\bфрод|мошеннич", "high", C.SECURITY),
    ("sec-session", "Управление сессиями", r"сесси", "low", C.SECURITY),
]


class SecurityNFRAgent(Agent):
    name = "security"
    title = "Агент ИБ и нефункциональных требований"
    description = "Опасные архитектурные решения (CVV, пароли, HTTP, MD5) и отсутствующие NFR/ИБ-требования."
    criteria = [C.SECURITY, C.NFR]
    llm_full_text = True
    llm_focus = ("Найди уязвимые решения в требованиях (хранение/логирование чувствительных данных, "
                 "слабая криптография, отсутствие MFA, незащищённые протоколы, обход проверок) и "
                 "отсутствующие нефункциональные требования (производительность, доступность, RTO/RPO, "
                 "мониторинг, шифрование, аудит). Ориентируйся на PCI DSS v4.0, OWASP ASVS, ГОСТ Р 57580.1.")

    def analyze(self, doc):
        out = []
        for r in doc.requirements:
            t = norm(r.text)
            for check, sev, msg, rec, ref in INSECURE:
                if check(t):
                    out.append(self.finding(C.SECURITY, sev, msg, r, recommendation=rec, reference=ref,
                                            key="insecure", confidence=0.9))
        text = norm(doc.full_text)
        for key, name, pat, sev, crit in REQUIRED:
            if not re.search(pat, text):
                out.append(self.finding(
                    crit, sev, f"Не заданы требования: {name}.",
                    recommendation=f"Добавьте измеримые требования: {name.lower()}.",
                    reference="ISO/IEC 25010; ГОСТ Р 57580.1; PCI DSS v4.0" if crit == C.SECURITY else "ISO/IEC 25010; ГОСТ 34.602-2020",
                    key=key, confidence=0.75))
        return out
