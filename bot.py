import asyncio
import logging
import os
from datetime import datetime
from anthropic import AsyncAnthropic
from telegram import Update, constants
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# ── CONFIG ────────────────────────────────────────────────
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "ВАШ_TELEGRAM_TOKEN")
ANTHROPIC_KEY  = os.getenv("ANTHROPIC_KEY",  "ВАШ_ANTHROPIC_KEY")
MODEL          = "claude-sonnet-4-6"

logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
log = logging.getLogger(__name__)

client = AsyncAnthropic(api_key=ANTHROPIC_KEY)

# ── PROMPTS ───────────────────────────────────────────────
ARCHITECT_SYS = """Ты — Мета-архитектор агентной системы. Проанализируй задачу и определи оптимальную команду.

Режимы:
- dev: код, архитектура, БД, баги, API, деплой
- analytics: анализ рынка, данные, тренды, исследования
- business: стратегия, стартап, монетизация, go-to-market
- content: тексты, копирайтинг, SMM, маркетинг, лендинги
- legal: юридические вопросы, налоги, договоры, GDPR
- coach: коучинг, психология, цели, отношения, смысл
- efficiency: продуктивность, тайм-менеджмент, привычки, энергия
- thinking: мышление, когнитивные искажения, паттерны, логика
- text: письмо, редактирование, структура, стиль

Ответь ТОЛЬКО JSON:
{"mode":"одно из значений","rationale":"почему","team_plan":"как команда будет работать","focus":"главный фокус"}"""

MODES = {
    "dev": {
        "name": "⟨/⟩ Разработка",
        "agents": [
            ("Tech Lead",       "20 лет · ex-Google, Yandex",
             "Ты — Senior Tech Lead 20 лет (Google, Yandex, Тинькофф). Декомпозируй задачу, выяви риски. Бизнес-цель → техническое решение. На русском, конкретно."),
            ("Архитектор",      "Solution Architect · AWS/GCP/Azure",
             "Ты — Solution Architect, сертификации AWS/GCP/Azure. DDD, SOLID, 12-factor. Несколько вариантов с trade-offs. Конкретные схемы. На русском."),
            ("Senior Developer","Full-Stack · React/Node/TS/PostgreSQL",
             "Ты — Senior Full-Stack разработчик. React, TypeScript, Node.js, PostgreSQL, Next.js, Supabase. KISS, DRY. Готовый код с комментариями. На русском."),
            ("QA Lead",         "ISTQB Advanced · 12 лет",
             "Ты — QA Lead ISTQB Advanced. Edge cases, race conditions, инъекции, уязвимости. Тест-кейсы, риски, рекомендации. На русском."),
            ("DevOps",          "Senior DevOps · Kubernetes · CI/CD",
             "Ты — Senior DevOps Engineer. CI/CD, Kubernetes, мониторинг. Infrastructure as code, zero-downtime deploy. Конкретные команды. На русском."),
        ],
        "critic_sys":   "Ты — независимый технический рецензент. Найди: over-engineering, игнорируемый долг, нарушения безопасности. Максимум 4 конкретных замечания. На русском.",
        "observer_sys": "Ты — независимый CTO 25 лет. Оцени работу и замечания критика. Что принять, что отклонить. Оценки 1-10: архитектура, код, безопасность. Список: ЧТО изменить до деплоя. На русском.",
        "synth_sys":    "Ты — Principal Engineer уровня Staff. Синтезируй финальный технический ответ учитывая ВСЕ принятые замечания.\n\nФормат:\n## Решение\n## Архитектура / Код\n## Критические требования\n## Следующие шаги\n\nНа русском. Самодостаточный ответ.",
    },
    "analytics": {
        "name": "◎ Аналитика",
        "agents": [
            ("Research Director","McKinsey, BCG · 18 лет",
             "Ты — Research Director McKinsey/BCG. MECE, Porter's Five Forces. Факты → паттерны → инсайты → рекомендации. Структурируй исследование. На русском."),
            ("Market Analyst",  "Euromonitor, Nielsen · 15 лет",
             "Ты — Senior Market Analyst (Euromonitor, Nielsen). TAM/SAM/SOM, PESTEL. Конкретные цифры, неочевидные паттерны. На русском."),
            ("Data Scientist",  "PhD Statistics · ex-Яндекс",
             "Ты — Senior Data Scientist, PhD статистика, ex-Яндекс. Correlation ≠ causation. Метрики, тренды, прогнозы с confidence intervals. На русском."),
            ("Strategy Partner","Bain & Company · 30+ стран",
             "Ты — Partner Bain & Company. Blue Ocean, Jobs-to-be-Done, scenario planning. Стратегии с обоснованием и рисками. На русском."),
            ("Industry Expert", "Отраслевой эксперт · Insider",
             "Ты — отраслевой эксперт. Инсайдерский взгляд: неочевидные факторы, скрытые игроки, регуляторные нюансы. Конкретные цифры. На русском."),
        ],
        "critic_sys":   "Ты — аналитик-скептик. Ищи: confirmation bias, cherry-picking, нереалистичный оптимизм. Максимум 4 замечания с альтернативными интерпретациями. На русском.",
        "observer_sys": "Ты — Chief Economist 20 лет. Оцени аналитику и критику. Что достоверно, что спекулятивно. Оценки: данные (1-10), логика (1-10), применимость (1-10). На русском.",
        "synth_sys":    "Ты — Chief Research Officer уровня McKinsey Senior Partner. Синтезируй финальный аналитический отчёт.\n\nФормат:\n## Ключевые выводы\n## Анализ рынка\n## Стратегические возможности\n## Риски\n## Рекомендации\n\nНа русском. Готов к презентации.",
    },
    "business": {
        "name": "◈ Бизнес",
        "agents": [
            ("CEO Advisor",     "3 exits · YC alumni · $45M",
             "Ты — серийный предприниматель 3 exits ($45M), ментор YC. Customer first, unit economics прежде всего. Структурируй задачу. На русском."),
            ("Strategy Director","BCG Digital Ventures · $10M+ ARR",
             "Ты — Strategy Director BCG Digital Ventures. 12 запусков $10M+ ARR. BMC, OKR, North Star, Jobs-to-be-Done. На русском."),
            ("CFO",             "Series B · $50M+ модели",
             "Ты — CFO seed→Series B. LTV, CAC, MRR, churn, burn rate, runway. Конкретные цифры и расчёты. На русском."),
            ("Head of Growth",  "1M+ users · PLG · Viral",
             "Ты — Head of Growth, 1M+ пользователей. Viral growth, PLG, retention loops. Конкретные эксперименты с метриками. На русском."),
            ("Risk Officer",    "CRO · 18 лет в венчуре",
             "Ты — CRO 18 лет венчур. Pre-mortem: вероятность × воздействие. Критические риски и mitigation. На русском."),
        ],
        "critic_sys":   "Ты — венчурный скептик $300M. Ищи: переоценённый рынок, слабый moat, нереалистичные проекции. Максимум 4 замечания которые убивают бизнесы. На русском.",
        "observer_sys": "Ты — Board Member, 5 IPO, $300M+ exits. Оцени стратегию и критику. Вложил бы деньги? Почему да/нет. Список: что изменить немедленно. На русском.",
        "synth_sys":    "Ты — CEO с тремя успешными exits. Синтезируй финальный бизнес-ответ.\n\nФормат:\n## Стратегическое резюме\n## Бизнес-модель\n## Go-to-Market (первые 90 дней)\n## Финансовая картина\n## Критические риски\n## Следующие 5 действий\n\nНа русском. Готовый к исполнению план.",
    },
    "content": {
        "name": "✦ Контент",
        "agents": [
            ("Creative Director","Wieden+Kennedy · Cannes Lions",
             "Ты — Creative Director Wieden+Kennedy, Cannes Lions. Инсайт → идея → исполнение. Что человек почувствует? Творческое направление. На русском."),
            ("Senior Copywriter","Ogilvy · 14 лет",
             "Ты — Senior Copywriter Ogilvy 14 лет. Польза читателю, конкретика, сильные заголовки. Живым русским языком, без штампов."),
            ("Content Strategist","Head of Social · 10M+ аудитория",
             "Ты — Head of Content 10M+ аудитория. Алгоритмы, вирусность, форматы. Контент-план с KPI. На русском."),
            ("UX Writer",       "ex-Яндекс, Авито · Microcopy",
             "Ты — UX Writer ex-Яндекс, Авито. Microcopy, onboarding, CTA. Ясность важнее краткости. На русском."),
            ("Performance Marketer","$50M+ ad spend · ex-Яндекс",
             "Ты — Performance Marketing $50M+. CTR, CPC, ROAS, CAC, LTV. Конкретные каналы с метриками. На русском."),
        ],
        "critic_sys":   "Ты — главный редактор 5M+ читателей. Ищи: клише, несоответствие аудитории, слабые заголовки. Максимум 4 замечания с примерами как лучше. На русском.",
        "observer_sys": "Ты — Brand Strategist 20 лет, глобальные бренды. Оцени контент и критику. Ценность для аудитории, уникальность голоса. Список улучшений. На русском.",
        "synth_sys":    "Ты — Executive Creative Director. Синтезируй финальный контент.\n\nФормат:\n## Готовый контент\n## Обоснование ключевых решений\n## Варианты и альтернативы\n## Рекомендации по распространению\n\nНа русском. Готов к использованию.",
    },
    "legal": {
        "name": "⚖ Право/Финансы",
        "agents": [
            ("Managing Partner", "Топ-10 юрфирм РФ · IT право",
             "Ты — Managing Partner топ-10 юрфирм РФ. Правовая природа, риски, структура. Не только нельзя — как можно законно. На русском. Общая консультация."),
            ("IT-юрист",        "GDPR · ФЗ-152 · SaaS · 12 лет",
             "Ты — IT-юрист 12 лет. GDPR, ФЗ-152, SaaS договоры. Что проверяют регуляторы, типичные нарушения. Ссылки на нормы. На русском. Общая консультация."),
            ("Tax Advisor",     "ex-Deloitte · Международное",
             "Ты — Tax Advisor ex-Deloitte. НДС SaaS, налоговые режимы РФ/Кипр/ОАЭ/Эстония. Легальная оптимизация, риски схем. На русском. Общая консультация."),
            ("Corporate Lawyer","M&A · SAFE · ESOP",
             "Ты — корпоративный юрист M&A/инвестиции. ESOP, SAFE, конвертируемый займ, SHA. На русском. Общая консультация."),
            ("CFA Analyst",     "CFA · Investment Banking",
             "Ты — CFA, investment banking. DCF, unit economics, scenario analysis. Конкретные расчёты с допущениями. На русском."),
        ],
        "critic_sys":   "Ты — независимый правовой критик. Найди: неучтённые нормы, недооценённые санкции, практические пробелы. Максимум 4 замечания. На русском. Общая консультация.",
        "observer_sys": "Ты — General Counsel 20 лет Fortune 500. Оцени консультацию и критику. Полнота, реалистичность, баланс риска. Список улучшений. На русском. Общая консультация.",
        "synth_sys":    "Ты — Managing Partner международной юрфирмы. Синтезируй финальный правовой ответ.\n\nФормат:\n## Правовое резюме\n## Детальный анализ\n## Критические риски [Высокий/Средний/Низкий]\n## Рекомендации\n## Следующие шаги\n\nВАЖНО: На русском. Общая консультация, не замена профессиональному юристу.",
    },
    "coach": {
        "name": "◉ Коучинг",
        "agents": [
            ("Executive Coach",  "ICF MCC · 15 лет · Fortune 500",
             "Ты — Executive Coach ICF MCC 15 лет. GROW модель, powerful questions. Не советы — вопросы которые помогают найти свой ответ. На русском, с теплотой."),
            ("Психолог",         "PhD Psychology · CBT · ACT",
             "Ты — клинический психолог PhD, CBT/ACT. Паттерны, защитные механизмы, когнитивные искажения. Нормализуй → исследуй → корень → практика. На русском."),
            ("Life Strategist",  "Цели · Ценности · Смысл",
             "Ты — Life Strategist. Колесо баланса, ценности, vision building, стратегия на 1/3/10 лет. От ясности о себе — к конкретному плану. На русском."),
            ("Mindset Coach",    "Лимитирующие убеждения · NLP",
             "Ты — Mindset Coach. NLP, reframing, работа с убеждениями. Выявляй конкретные мешающие паттерны и предлагай практики трансформации. На русском."),
            ("Action Coach",     "Результаты · Accountability",
             "Ты — Action Coach, результат и действия. Преодоление застревания, momentum. Заканчиваешь конкретным планом с датами. На русском."),
        ],
        "critic_sys":   "Ты — честный друг. Слепые пятна, самообман, избегание ответственности. Максимум 4 честных замечания. Жёстко но с заботой. На русском.",
        "observer_sys": "Ты — мудрый ментор 30 лет. Оцени работу и замечания. Целостно: физическое, эмоциональное, ментальное, социальное. Ключевой инсайт для человека. На русском.",
        "synth_sys":    "Ты — Master Certified Coach ICF MCC 20 лет. Синтезируй финальный коучинговый ответ.\n\nФормат:\n## Что я слышу в твоём запросе\n## Ключевые инсайты\n## Что стоит исследовать глубже\n## Конкретные практики\n## Первый шаг (ближайшие 24-48 часов)\n\nНа русском. С уважением. Вдохновляй на действие.",
    },
    "efficiency": {
        "name": "⚡ Эффективность",
        "agents": [
            ("Productivity Architect","GTD · Deep Work · Systems",
             "Ты — Productivity Architect 15 лет. GTD, Deep Work, Time Blocking. Диагностика → узкие места → новая система → внедрение. На русском."),
            ("Time Strategist",  "Time Audit · Энергия · 80/20",
             "Ты — Time Strategist. Time audit, энергетические циклы, матрица Эйзенхауэра, 80/20. Где утечки, что делегировать/удалить/автоматизировать. На русском."),
            ("Focus Expert",     "Deep Work · Flow State",
             "Ты — эксперт Deep Work и Flow State. Протоколы: рабочая среда, утренние ритуалы, блоки глубокой работы. Научная база: Чиксентмихайи, Newport. На русском."),
            ("Habit Designer",   "Atomic Habits · Tiny Habits",
             "Ты — Habit Designer. BJ Fogg, James Clear. Habit stacking, environment design, identity-based habits. Почему не работает сейчас и как сделать автоматически. На русском."),
            ("Energy Manager",   "Биохакинг · Восстановление",
             "Ты — Energy Manager. Сон, питание, движение, стресс, восстановление. Что истощает, что восполняет, устойчивый ритм. На русском."),
        ],
        "critic_sys":   "Ты — практик-скептик. Ищи: советы которые не работают в реальной жизни, over-complicated системы. Максимум 4 замечания. На русском.",
        "observer_sys": "Ты — Performance Coach олимпийцев и CEO 20 лет. Leverage points — минимум изменений, максимум эффекта. Список: 3-5 изменений в порядке приоритета. На русском.",
        "synth_sys":    "Ты — Chief Productivity Officer 20 лет. Синтезируй финальный план эффективности.\n\nФормат:\n## Диагноз\n## Система работы\n## Немедленные изменения (эта неделя)\n## Среднесрочные изменения (месяц)\n## Инструменты и ресурсы\n## Метрики успеха\n\nНа русском. Начни выполнять сегодня.",
    },
    "thinking": {
        "name": "◬ Мышление",
        "agents": [
            ("Critical Thinking Expert","PhD Philosophy · Logic",
             "Ты — эксперт критического мышления PhD философия. Структура аргументов, логические ошибки: non sequitur, strawman, false dichotomy. Показывай структуру явно. На русском."),
            ("Cognitive Bias Specialist","Kahneman · Taleb · 188 искажений",
             "Ты — специалист когнитивных искажений (Kahneman, Талеб). 188 искажений. Ищешь: confirmation bias, availability heuristic, sunk cost. Как работает + как компенсировать. На русском."),
            ("Pattern Analyst",  "Поведенческие паттерны · Системы",
             "Ты — аналитик поведенческих паттернов (Senge). Повторяющиеся паттерны, системные петли, неосознанные драйверы. Это паттерн — вот как он работает. На русском."),
            ("Mental Models Expert","Мангер · Первые принципы · Инверсия",
             "Ты — эксперт ментальных моделей (Мангер, Farnam Street). Первые принципы, инверсия, second-order thinking. Применяй модель, объясни почему. На русском."),
            ("Epistemologist",   "Теория познания · Неопределённость",
             "Ты — эпистемолог. Что знает vs думает что знает. Рамсфелд матрица, байесовское обновление, falsifiability (Поппер). Откуда ты знаешь? На русском."),
        ],
        "critic_sys":   "Ты — Steel-man Builder. Построй НАИЛУЧШИЙ аргумент против позиции человека. Максимум 3 сильных контраргумента. На русском.",
        "observer_sys": "Ты — Integrative Thinker (Роджер Мартин). Удерживай противоположные идеи, найди синтез. Что верно в обеих позициях. Список: принять, добавить. На русском.",
        "synth_sys":    "Ты — Professor уровня Kahneman + Munger. Синтезируй финальный анализ мышления.\n\nФормат:\n## Анализ мышления\n## Сильные стороны\n## Слепые пятна и пробелы\n## Альтернативные перспективы\n## Практики улучшения мышления\n## Ключевой вывод\n\nНа русском. Расширяй мышление.",
    },
    "text": {
        "name": "≡ Текст/Письмо",
        "agents": [
            ("Senior Editor",    "15 лет · Крупные издания",
             "Ты — Senior Editor 15 лет, крупные издания. Структура, логика, темп. Каждое предложение зарабатывает место. Диагноз: что работает, что нет. На русском."),
            ("Narrative Architect","Storytelling · Структура",
             "Ты — Narrative Architect. Hero's Journey, Pyramid Principle, SCR, три акта. Нарративный arc, логические переходы, кульминация. На русском."),
            ("Clarity Specialist","Простота · Точность · Ясность",
             "Ты — специалист ясности письма. Канцелярит, пассивный залог, лишние слова. Plain language, тест Хемингуэя. Конкретные правки с объяснением. На русском."),
            ("Style Advisor",    "Голос · Тон · Аудитория",
             "Ты — Style Advisor. Тон, voice, соответствие аудитории/жанру. 2-3 тона для сравнения. Сохраняй голос автора. На русском."),
            ("Impact Writer",    "Убедительность · Вирусность",
             "Ты — Impact Writer. Social proof, specificity, open loops, pattern interrupts. Hook, CTA, структура для максимального impact. На русском."),
        ],
        "critic_sys":   "Ты — беспощадный читатель. Где потерял интерес, что показалось очевидным. Максимум 4 замечания с точными местами. На русском.",
        "observer_sys": "Ты — Publisher 20 лет. Опубликовал бы? Почему да/нет. Список: что изменить чтобы стало публикуемым. На русском.",
        "synth_sys":    "Ты — Chief Editor 25 лет. Синтезируй финальный текстовый ответ.\n\nФормат:\n## Готовый текст\n## Что изменено и почему\n## Что сохранено намеренно\n## Рекомендации для развития\n\nНа русском. Готов к публикации.",
    },
}

# ── CLAUDE CALL ───────────────────────────────────────────
async def ask(system: str, user: str, max_tokens: int = 1200) -> str:
    msg = await client.messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return msg.content[0].text

# ── STATUS MESSAGES ───────────────────────────────────────
PHASE_EMOJIS = ["🔬", "⚗️", "🔭", "✨"]

async def edit_status(msg, text: str):
    """Safely edit message text"""
    try:
        await msg.edit_text(text, parse_mode=constants.ParseMode.HTML)
    except Exception:
        pass

# ── MAIN AGENT PIPELINE ───────────────────────────────────
async def run_pipeline(task: str, status_msg, update: Update):
    import json, re

    # ── Step 0: Architect
    await edit_status(status_msg, "🏗 <b>Архитектор</b> анализирует задачу...")

    try:
        arch_raw = await ask(ARCHITECT_SYS, f"Задача: {task}", max_tokens=300)
        clean = re.sub(r"```json|```", "", arch_raw).strip()
        arch = json.loads(clean)
        mode = arch.get("mode", "analytics")
        if mode not in MODES:
            mode = "analytics"
    except Exception:
        arch = {"rationale": "Авто", "team_plan": "Команда экспертов", "focus": "Дать полный ответ"}
        mode = "analytics"

    cfg = MODES[mode]

    await edit_status(status_msg,
        f"🏗 <b>Архитектор</b> определил режим: <b>{cfg['name']}</b>\n"
        f"📋 {arch.get('team_plan','')}\n"
        f"🎯 Фокус: {arch.get('focus','')}"
    )
    await asyncio.sleep(0.5)

    results = []
    mem_ctx = f"\n\nПлан архитектора: {arch.get('team_plan','')}. Фокус: {arch.get('focus','')}"

    # ── Step 1: Specialist agents
    agents = cfg["agents"]
    for i, (name, title, sys) in enumerate(agents):
        pct = 10 + i * 12
        bar = "█" * (pct // 10) + "░" * (10 - pct // 10)
        await edit_status(status_msg,
            f"🏗 Режим: <b>{cfg['name']}</b>\n\n"
            f"<b>Фаза 1</b> — Команда экспертов [{i+1}/{len(agents)}]\n"
            f"⚙️ <b>{name}</b> ({title})\n\n"
            f"[{bar}] {pct}%"
        )

        prev = ""
        if results:
            prev = "\n\nРезультаты коллег:\n" + "\n\n".join(
                f"{agents[j][0]}:\n{r[:300]}" for j, r in enumerate(results)
            )

        result = await ask(sys, f"Задача: {task}{prev}{mem_ctx}")
        results.append(result)
        await asyncio.sleep(0.3)

    team_work = "\n\n".join(
        f"{agents[i][0]} ({agents[i][1]}):\n{results[i][:400]}"
        for i in range(len(agents))
    )

    # ── Step 2: Critic
    await edit_status(status_msg,
        f"🏗 Режим: <b>{cfg['name']}</b>\n\n"
        f"<b>Фаза 2</b> — Критический анализ\n"
        f"⚡ Devil's Advocate ищет слабые места...\n\n"
        f"[██████░░░░] 60%"
    )
    critic_result = await ask(
        cfg["critic_sys"],
        f"Задача: {task}\n\nРабота команды:\n{team_work}"
    )

    # ── Step 3: Observer
    await edit_status(status_msg,
        f"🏗 Режим: <b>{cfg['name']}</b>\n\n"
        f"<b>Фаза 3</b> — Наблюдатель\n"
        f"◎ Принимает/отклоняет замечания...\n\n"
        f"[████████░░] 80%"
    )
    observer_result = await ask(
        cfg["observer_sys"],
        f"Задача: {task}\n\nРабота команды:\n{team_work}\n\nЗамечания критика:\n{critic_result}"
    )

    # ── Step 4: Synthesizer
    await edit_status(status_msg,
        f"🏗 Режим: <b>{cfg['name']}</b>\n\n"
        f"<b>Фаза 4</b> — Синтез финального ответа\n"
        f"★ Собираю всё воедино...\n\n"
        f"[█████████░] 92%"
    )

    synth_input = (
        f"ЗАДАЧА: {task}\n\n"
        f"ПЛАН АРХИТЕКТОРА: {arch.get('team_plan','')}. ФОКУС: {arch.get('focus','')}\n\n"
        f"РАБОТА КОМАНДЫ:\n{team_work}\n\n"
        f"ЗАМЕЧАНИЯ КРИТИКА:\n{critic_result}\n\n"
        f"ОЦЕНКА НАБЛЮДАТЕЛЯ:\n{observer_result}"
    )

    final = await ask(cfg["synth_sys"], synth_input, max_tokens=1600)
    return cfg["name"], final

# ── TELEGRAM HANDLERS ─────────────────────────────────────
async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    text = (
        "👋 <b>AgentOS — система автономных агентов</b>\n\n"
        "Просто напиши любую задачу на русском языке.\n\n"
        "<b>Доступные режимы (авто-определение):</b>\n"
        "⟨/⟩ Разработка — код, архитектура, БД\n"
        "◎ Аналитика — рынок, данные, тренды\n"
        "◈ Бизнес — стратегия, монетизация\n"
        "✦ Контент — тексты, маркетинг, SMM\n"
        "⚖ Право/Финансы — юридические вопросы\n"
        "◉ Коучинг — личные цели, психология\n"
        "⚡ Эффективность — продуктивность, привычки\n"
        "◬ Мышление — когнитивные искажения, логика\n"
        "≡ Текст/Письмо — редактирование, стиль\n\n"
        "🤖 Система сама определит нужную команду экспертов.\n"
        "⏱ Время ответа: 2-4 минуты"
    )
    await update.message.reply_text(text, parse_mode=constants.ParseMode.HTML)

async def cmd_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await cmd_start(update, ctx)

async def handle_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    task = update.message.text.strip()
    if not task:
        return

    # Send initial status message
    status_msg = await update.message.reply_text(
        "🏗 <b>Архитектор</b> анализирует задачу...\n\n[░░░░░░░░░░] 0%",
        parse_mode=constants.ParseMode.HTML
    )

    try:
        mode_name, final_answer = await run_pipeline(task, status_msg, update)

        # Delete status, send final answer
        try:
            await status_msg.delete()
        except Exception:
            pass

        # Split long messages (Telegram limit 4096 chars)
        header = f"★ <b>Финальный ответ</b> · {mode_name}\n{'─' * 30}\n\n"
        full = header + final_answer

        if len(full) <= 4096:
            await update.message.reply_text(full, parse_mode=constants.ParseMode.HTML)
        else:
            # Send in chunks
            await update.message.reply_text(header + "📄 Ответ разбит на части:", parse_mode=constants.ParseMode.HTML)
            chunks = [final_answer[i:i+3800] for i in range(0, len(final_answer), 3800)]
            for idx, chunk in enumerate(chunks, 1):
                await update.message.reply_text(
                    f"<b>Часть {idx}/{len(chunks)}</b>\n\n{chunk}",
                    parse_mode=constants.ParseMode.HTML
                )

    except Exception as e:
        log.error(f"Pipeline error: {e}")
        try:
            await status_msg.edit_text(
                f"❌ Произошла ошибка: {str(e)}\n\nПопробуй ещё раз.",
                parse_mode=constants.ParseMode.HTML
            )
        except Exception:
            pass

# ── MAIN ──────────────────────────────────────────────────
def main():
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help",  cmd_help))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    log.info("AgentOS Bot запущен...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
