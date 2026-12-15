// Public, human-readable product facts. Keep platform availability explicit in every language.
const pages = [
  {
    lang: "ru", path: "o-vetai", locale: "ru_RU",
    title: "VetAI в Telegram — анализы, фото и дневник наблюдений за питомцем",
    description: "Как разобрать бланк анализов кошки или собаки, описать изменения на фото и подготовить вопросы ветеринару с помощью VetAI.",
    heading: "Как подготовиться к приёму с VetAI",
    lead: "VetAI — мини-приложение в Telegram для владельцев кошек и собак. В нём можно разобрать бланк анализов, описать изменения на снимке и обсудить наблюдения с ИИ.",
    action: "Открыть VetAI в Telegram", label: "Язык", example: "Что спросить в чате",
    query: "У меня два бланка за разные даты. Какие значения стоит выписать вместе с единицами и интервалами, чтобы показать динамику на приёме?",
    sections: [
      ["Как проверить анализы по фото или PDF", "Уберите имя и контакты с документа. Загрузите один чёткий бланк. Проверьте каждую цифру, единицу и интервал по оригиналу. Если в таблице есть предыдущий результат, сверьте дату нужной колонки."],
      ["Что можно узнать по фотографии", "Сделайте общий план и крупный снимок при естественном освещении. Запишите, когда заметили изменение. ИИ может описать видимые детали, но фотографии недостаточно для диагноза."],
      ["Где работает VetAI и сколько стоит", "Официальный бот — @vetai_app_bot. В Telegram доступны русский и английский языки. В бета-версии бесплатно до 10 запросов в день. Отдельная версия для iPhone пока не опубликована."],
      ["Что происходит с данными", "Для обработки запросов сервис использует сторонние модели ИИ. Текст чата и результаты проверок могут сохраняться в сервисе. Не отправляйте личные данные."]
    ],
    warning: "ИИ может ошибаться. Обсудите результат с ветеринаром. Если помощь нужна срочно, обращайтесь в клинику сразу."
  },
  {
    lang: "en", path: "en", locale: "en_US",
    title: "VetAI on Telegram | Cat and dog lab reports and pet photos",
    description: "Review your pet’s lab report from a photo or PDF and prepare questions for your vet. Learn how to use VetAI in Telegram.",
    heading: "Get ready for your vet visit with VetAI",
    lead: "VetAI is a Telegram mini app for cat and dog owners. It helps you read a lab report, describe visible changes in a photo and organize observations in an AI chat.",
    action: "Open VetAI in Telegram", label: "Language", example: "Try asking the chat",
    query: "I have two lab reports from different dates. Which values, units and reference ranges should I put side by side for my vet?",
    sections: [
      ["How to review a lab report from a photo or PDF", "Hide personal details and upload a clear page. Check the numbers, units and reference intervals against the original. If the report shows earlier measurements, check the date above each column."],
      ["What a pet photo can show", "Take a wider shot and a close-up in daylight. Note when you first noticed the change. AI can describe visible details. A photo alone cannot establish a diagnosis."],
      ["Where to find VetAI and what it costs", "The official bot is @vetai_app_bot. The Telegram beta supports English and Russian and includes up to 10 free requests per day. A standalone iPhone app has not been released."],
      ["How data is handled", "Requests are processed with third-party AI services. Chat text and results may be stored by the service. Remove personal information before uploading."]
    ],
    warning: "AI can make mistakes. Discuss results with a veterinarian. For urgent concerns, contact a veterinary clinic immediately."
  },
  {
    lang: "es", path: "es", locale: "es_ES",
    title: "VetAI en Telegram | Análisis de perros y gatos y fotos de mascotas",
    description: "Prepara la consulta veterinaria con VetAI. Aprende a revisar un análisis de tu mascota en foto o PDF y a organizar tus preguntas.",
    heading: "Prepara la visita al veterinario con VetAI",
    lead: "VetAI es una miniaplicación de Telegram para quienes tienen perros o gatos. Ayuda a leer informes, describir cambios visibles en fotos y organizar observaciones en un chat con IA.",
    action: "Abrir VetAI en Telegram", label: "Idioma", example: "Ejemplo de pregunta",
    query: "Tengo dos análisis de fechas distintas. ¿Qué valores, unidades e intervalos de referencia conviene comparar para mostrárselos al veterinario?",
    sections: [
      ["Cómo revisar un análisis en foto o PDF", "Oculta tus datos personales y sube una página legible. Comprueba los valores, las unidades y los intervalos de referencia en el original. Si hay resultados anteriores, revisa la fecha de cada columna."],
      ["Qué se puede observar en una foto", "Haz una foto general y otra de cerca con luz natural. Anota cuándo notaste el cambio. La IA puede describir detalles visibles. Una foto por sí sola no permite establecer un diagnóstico."],
      ["Disponibilidad e idiomas", "El bot oficial es @vetai_app_bot. La versión beta de Telegram está disponible en inglés y ruso, con hasta 10 consultas gratuitas al día. La aplicación independiente para iPhone aún no se ha publicado."],
      ["Privacidad", "Las solicitudes se procesan con servicios de IA de terceros. El servicio puede guardar conversaciones y resultados. Elimina tus datos personales antes de enviar archivos."]
    ],
    warning: "La IA puede equivocarse. Consulta los resultados con tu veterinario. En caso de urgencia, acude directamente a una clínica veterinaria."
  }
];

export function languageLinks(base, label = "Язык") {
  return `<div class="languages" role="navigation" aria-label="${label}">${pages.map((p, i) =>
    `<a lang="${p.lang}" hreflang="${p.lang}" href="${base}${p.path}/">${["Русский", "English", "Español"][i]}</a>`).join(" · ")}</div>`;
}

export function discovery(base, origin, bot, emit) {
  const alternate = [...pages, { lang: "x-default", path: "en" }].map(p =>
    `<link rel="alternate" hreflang="${p.lang}" href="${origin}${p.path}/">`).join("\n");
  for (const p of pages) {
    const url = origin + p.path + "/";
    const schema = {
      "@context": "https://schema.org", "@type": "WebPage", name: p.title, inLanguage: p.lang,
      url, description: p.description,
      mainEntity: {
        "@type": "WebApplication", "@id": origin + "#vetai", name: "VetAI",
        url: origin, sameAs: ["https://t.me/vetai_app_bot"], inLanguage: ["ru", "en"],
        operatingSystem: "Telegram", applicationCategory: "LifestyleApplication",
        offers: { "@type": "Offer", price: "0", priceCurrency: "USD" }
      }
    };
    emit({type:"asset",fileName:p.path + "/index.html", source:`<!doctype html>
<html lang="${p.lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>${p.title}</title><meta name="description" content="${p.description}">
<link rel="canonical" href="${url}">${alternate}
<link rel="icon" href="${base}vetai.png"><link rel="stylesheet" href="${base}site.css">
<meta property="og:url" content="${url}"><meta property="og:type" content="website">
<meta property="og:title" content="${p.title}"><meta property="og:locale" content="${p.locale}">
<meta property="og:image" content="${origin}vetai.png"><meta property="og:description" content="${p.description}">
<script type="application/ld+json">${JSON.stringify(schema)}</script><script defer src="${base}entry.js"></script>
</head><body style="margin:0"><div class="site"><header><a class="brand" href="${base}"><img width="35" height="35" src="${base}vetai.png" alt="">VetAI</a></header>
<main><article>${languageLinks(base,p.label)}<h1>${p.heading}</h1><p class="lead">${p.lead}</p>
<a class="open" href="${bot}seo_${p.lang}">${p.action} ↗</a>
${p.sections.map(([h,t])=>`<h2>${h}</h2><p>${t}</p>`).join("")}
<blockquote><small>${p.example}</small>${p.query}</blockquote><p class="note">${p.warning}</p>
</article></main></div></body></html>`});
  }
  emit({ type: "asset", fileName: "llms.txt", source: [
    "# VetAI", "", "> Telegram mini app for cat and dog owners. English and Russian. AI can make mistakes. Consult a veterinarian.",
    "", "## Official resources", "", "- [Telegram mini app](https://t.me/vetai_app_bot)",
    ...pages.map(p => `- [${p.title}](${origin}${p.path}/)`),
    "- [Printable visit notes in Russian](" + origin + "zametka/)", ""
  ].join("\n") });
  return pages.map(p => p.path + "/");
}
