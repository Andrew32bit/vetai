import { discovery, languageLinks } from "./discovery.js";
import { visit, visitPage } from "./visit.js";
const origin = "https://andrew32bit.github.io/vetai/";
const bot = "https://t.me/vetai_app_bot?startapp=src_";
const guides = [
  {
    slug: "analizy", tag: "lab", label: "Анализы",
    title: "Расшифровка анализа крови кошки или собаки",
    description: "Как подготовить бланк для VetAI, сверить распознанные значения и составить список вопросов ветеринару.",
    intro: "Получили результаты из лаборатории и не знаете, с чего начать? В VetAI можно загрузить фото или PDF и попросить ИИ объяснить названия показателей простыми словами.",
    steps: [
      ["Подготовьте бланк", "Закройте свои имя, телефон и адрес. Оставьте видимыми названия показателей, результаты, единицы измерения и диапазоны лаборатории. Если снимаете на телефон, расправьте лист и проверьте, что мелкие цифры читаются."],
      ["Выберите «Анализы/УЗИ»", "Укажите вид питомца при первом входе. Загрузите один снимок или PDF. VetAI читает первую страницу PDF, поэтому другие страницы лучше сохранить отдельными изображениями."],
      ["Сверьте цифры с оригиналом", "Пройдите строку за строкой. Проверьте десятичные запятые, знаки и единицы измерения. При ошибке распознавания повторите снимок. Возьмите исходный бланк на приём."],
    ],
    example: "Что означает этот показатель? Есть ли в бланке предыдущие значения для сравнения? Что важно уточнить на приёме?",
  },
  {
    slug: "foto", tag: "photo", label: "Фото",
    title: "Как сфотографировать кожу, уши или глаза питомца",
    description: "Как сделать чёткое фото кошки или собаки для предварительного разбора в VetAI и что написать в комментарии.",
    intro: "По одному крупному плану бывает трудно понять, где именно находится пятно. Сделайте два кадра, чтобы на одном было видно место, а на другом — детали.",
    steps: [
      ["Снимите общий план", "Выберите место у окна с мягким светом. Снимите питомца так, чтобы было понятно, какая часть тела попала в кадр. Подпишите для себя сторону, например «левая передняя лапа»."],
      ["Проверьте резкость", "Для второго кадра коснитесь нужной области на экране телефона и дождитесь фокусировки. Отключите фильтры и вспышку. Если питомец отворачивается или беспокоится, остановитесь."],
      ["Добавьте наблюдения", "В разделе «Фото» выберите самый чёткий снимок. Укажите место, когда заметили изменение и как оно выглядит сейчас. Сохраните оба оригинала для ветеринара."],
    ],
    example: "У собаки на левой передней лапе со вчерашнего вечера видно розовое пятно. Сегодня оно выглядит так же. Собака часто лижет это место.",
  },
  {
    slug: "simptomy", tag: "chat", label: "Чат",
    title: "Как описать симптомы кошки или собаки ветеринару",
    description: "Простой шаблон сообщения о самочувствии питомца. Запишите наблюдения в чате VetAI и подготовьте вопросы к приёму.",
    intro: "Когда за питомца тревожно, легко забыть детали. Соберите наблюдения в короткую заметку. Её можно показать врачу или использовать как первое сообщение в чате с ИИ.",
    steps: [
      ["Начните с привычного поведения", "Укажите вид и возраст питомца. Опишите, что для него обычно и что изменилось. Фраза «не подошёл к миске утром и вечером» точнее, чем «стал странным»."],
      ["Запишите последовательность", "Отметьте время первого изменения, сколько раз оно повторилось и что происходило между эпизодами. Если точного времени нет, укажите примерное."],
      ["Сформулируйте вопрос", "Откройте «Чат» и попросите помочь составить список вопросов к врачу. Не добавляйте личные данные. Перед приёмом проверьте, что в списке остались только те факты, которые вы наблюдали."],
    ],
    example: "Моему коту 4 года. Обычно он играет перед сном, а последние два вечера прячется под диваном. Ест как обычно. Какие ещё наблюдения записать для врача?",
  },
  {
    slug: "dnevnik", tag: "diary", label: "Дневник",
    title: "Как вести дневник наблюдений за питомцем всей семьёй",
    description: "Пример записей после двух прогулок с собакой. Как договориться о формате, не посчитать одно событие дважды и подготовить краткую заметку к приёму.",
    intro: "Утром с собакой гулял один человек, вечером другой. К приёму оба помнят, что собака «весь день лизала лапу». Как понять, сколько раз это было на самом деле?",
    steps: [
      ["Выберите одно место для записей", "Подойдёт закреплённое сообщение в семейном чате или общий блокнот. Договоритесь записывать дату, время, кто был рядом и что именно видел. Укажите, какая лапа, со стороны самой собаки."],
      ["Отделите наблюдение от пересказа", "Если оба видели один эпизод, добавьте детали к первой записи. Если о нём только рассказали в чате, не заводите вторую строку. Пробел в дневнике означает, что сведений нет."],
      ["Сведите записи перед приёмом", "Соберите события по порядку, посчитайте отдельные эпизоды и подпишите видео теми же датами. В шаблоне ниже отведите по одной строке на прогулку. Скопируйте заметку, чтобы сохранить её у себя."],
    ],
    example: "12 мая, 08:15. После прогулки Ричи лизал левую переднюю лапу около минуты. 12 мая, 19:20. После вечерней прогулки повторилось, есть видео. Днём дома никого не было.",
  },
  {
    slug: "iz-priyuta", tag: "shelter", label: "Первый визит",
    title: "Что записать перед первым визитом к ветеринару с питомцем из приюта",
    description: "Как собрать сведения из документов приюта, отметить неизвестные даты и рассказать врачу о первых днях кошки или собаки дома.",
    intro: "В паспорте есть несколько отметок, волонтёр прислал голосовое сообщение, а точный возраст неизвестен. Разделите эту информацию на три короткие части.",
    steps: [
      ["Что указано в документах", "Сложите паспорт и выписки в одну папку. Выпишите даты так, как они записаны. Если часть текста неразборчива, отметьте страницу, которую хотите показать врачу."],
      ["Что рассказали в приюте", "Отдельно запишите сведения со слов волонтёра. Так фраза «примерно два года» не превратится в придуманную дату рождения. Если сведений нет, оставьте поле пустым."],
      ["Что заметили дома", "Укажите дату переезда, привычный распорядок и одно-два наблюдения своими словами. Добавьте вопросы, которые хочется успеть задать. В клинике покажите и заметку, и исходные документы."],
    ],
    example: "Кошка Луна, дома с 5 июня. По словам волонтёра, ей около двух лет. Днём прячется за креслом, вечером выходит к миске. В паспорте на странице 4 плохо видна дата. Какие сведения ещё запросить у приюта?",
  },
];

const home = {
  title: "VetAI — ИИ-помощник для владельцев кошек и собак в Telegram",
  description: "Разберите анализы питомца по фото или PDF, покажите снимок и опишите симптомы в чате с ИИ. В бета-версии VetAI бесплатно доступны 10 запросов в день.",
};

function head(page, base) {
  const canonical = origin + (page.slug ? page.slug + "/" : "");
  const schema = page === visit
    ? { "@type": "WebApplication", name: visit.title, operatingSystem: "Web", applicationCategory: "LifestyleApplication", offers: { "@type": "Offer", price: "0", priceCurrency: "RUB" } }
    : page.slug
    ? { "@type": "Article", headline: page.title, author: { "@type": "Organization", name: "VetAI" } }
    : { "@type": "WebApplication", name: "VetAI", operatingSystem: "Telegram", applicationCategory: "LifestyleApplication",
        offers: { "@type": "Offer", price: "0", priceCurrency: "RUB" } };
  return `<title>${page.title}</title>
    <meta name="description" content="${page.description}">
    <link rel="canonical" href="${canonical}">
    <link rel="icon" href="${base}vetai.png">
    <link rel="stylesheet" href="${base}site.css">
    <script defer src="${base}entry.js"></script>
    <meta property="og:type" content="${page.slug && page !== visit ? "article" : "website"}">
    <meta property="og:locale" content="ru_RU">
    <meta property="og:url" content="${canonical}">
    <meta property="og:title" content="${page.title}">
    <meta property="og:description" content="${page.description}">
    <meta property="og:image" content="${origin}vetai.png">
    <script type="application/ld+json">${JSON.stringify({ "@context": "https://schema.org", ...schema, url: canonical, description: page.description, inLanguage: "ru" })}</script>`;
}

function content(page, base) {
  const links = guides.filter(g => g !== page).map(g =>
    `<a href="${base}${g.slug}/"><small>${g.label}</small><strong>${g.title}</strong><span aria-hidden="true">↗</span></a>`).join("");
  const button = `<a class="open" href="${bot}seo_${page.tag || "home"}">Открыть VetAI в Telegram <span aria-hidden="true">↗</span></a>`;
  const article = page.slug ? `<article>
    <a href="${base}">← Все возможности VetAI</a>
    <h1>${page.title}</h1><p class="lead">${page.intro}</p>
    ${page.steps.map(([title, text], i) => `<h2>${i+1}. ${title}</h2><p>${text}</p>`).join("")}
    <blockquote><small>Пример</small>${page.example}</blockquote>
    ${page.tag === "shelter" ? `<p><a href="${base}first-visit.pdf" download><u>Скачать памятку «Из приюта домой» (PDF, 1 страница) ↓</u></a></p>` : ""}
    ${button}</article>` : `
    <section class="hero"><div>
      <small>Для владельцев кошек и собак</small>
      <h1>Что беспокоит <em>питомца?</em></h1>
      <p class="lead">Покажите фото, загрузите анализы или опишите симптомы. ИИ-помощник VetAI поможет подготовиться к разговору с ветеринаром.</p>
      ${button}<p class="limit">Бесплатно · 10 запросов в день в бета-версии</p>
    </div><img src="${base}friends.svg" width="510" height="420" alt="Кошка и собака рядом"></section>`;
  return `<div class="site"><header><a class="brand" href="${base}"><img width="35" height="35" src="${base}vetai.png" alt="">VetAI</a>
    <a href="https://t.me/vetai_channel">Канал в Telegram ↗</a></header>
    <main>${article}
    ${page.slug ? "" : languageLinks(base)}
    <a class="visit-link" href="${base}zametka/?src=${page.tag || "home"}"><span>Составить заметку к приёму у ветеринара ↗</span> Бесплатно · Без регистрации · Печать и PDF</a>
    <p class="note">ИИ может ошибаться. Обсудите результат с ветеринаром. Если питомцу нужна срочная помощь, сразу обратитесь в клинику.</p>
    <h2>${page.slug ? "Читайте также" : "С чего начать"}</h2><nav>${links}</nav>
    ${page.slug ? "" : `<section class="faq"><h2>Частые вопросы</h2>
      <details><summary>Как открыть приложение?</summary><p>Нажмите «Открыть VetAI в Telegram» и подтвердите запуск. Выберите кошку или собаку. Имя, породу и город можно пропустить.</p></details>
      <details><summary>Кто отвечает в чате?</summary><p>Ответы формирует искусственный интеллект. Он помогает собрать наблюдения и объяснить термины. Для диагноза и назначения лечения нужен ветеринар.</p></details>
      <details><summary>Какие данные отправлять?</summary><p>Уберите с бланка контакты и личные данные. Запросы передаются провайдерам ИИ для обработки. Текст чата и результаты проверок сохраняются в сервисе.</p></details>
      </section>`}</main>
    <footer>VetAI <a href="${bot}seo_footer">Перейти к боту ↗</a></footer></div>`;
}

export function publicSite() {
  let base;
  return {
    name: "vetai-public-site",
    configResolved(config) { base = config.base; },
    transformIndexHtml(html) {
      return html.replace("<!-- public-head -->", head(home, base)).replace("<!-- public-page -->", content(home, base));
    },
    generateBundle() {
      for (const guide of guides) {
        this.emitFile({ type: "asset", fileName: guide.slug + "/index.html",
          source: `<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">${head(guide, base)}</head><body style="margin:0">${content(guide, base)}</body></html>` });
      }
      this.emitFile({ type: "asset", fileName: visit.slug + "/index.html",
        source: `<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="referrer" content="no-referrer">${head(visit, base)}
        <link rel="stylesheet" href="${base}visit.css"><script defer src="${base}visit.js"></script></head><body style="margin:0">${visitPage(base, bot, origin)}</body></html>` });
      const paths = ["", visit.slug + "/", ...discovery(base, origin, bot, file => this.emitFile(file)), ...guides.map(g => g.slug + "/")];
      this.emitFile({ type: "asset", fileName: "sitemap.xml",
        source: `<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">${paths.map(path => `<url><loc>${origin}${path}</loc></url>`).join("")}</urlset>` });
    },
  };
}
