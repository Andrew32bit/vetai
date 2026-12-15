export const visit = {
  slug: "zametka",
  title: "Заметка к приёму у ветеринара — бесплатный шаблон VetAI",
  description: "Запишите наблюдения за кошкой или собакой и вопросы ветеринару. Готовый текст можно скопировать, распечатать или сохранить в PDF. Без регистрации.",
};

const fields = [
  ["Питомец", "Например, корги Ричи, 4 года", 1],
  ["Что вы заметили?", "После прогулки Ричи долго лижет левую переднюю лапу.", 2],
  ["Когда и сколько раз?", "Вчера около 19 часов и сегодня утром.", 2],
  ["Что есть с собой?", "Видео после прогулки, выписка с прошлого приёма.", 2],
  ["Что спросить у врача?", "Что ещё отмечать до следующего визита?", 2],
];

export function visitPage(base, bot, origin) {
  return `<div class="site visit">
    <header><a class="brand" href="${base}"><img width="35" height="35" src="${base}vetai.png" alt="">VetAI</a>
      <a href="${base}">Все материалы ↗</a></header>
    <main>
      <div class="intro"><div><small>Бесплатный шаблон · Без регистрации</small>
        <h1>Заметка к приёму <em>у ветеринара</em></h1>
        <p>Заполните нужные поля. Текст останется на этой странице. Скопируйте его перед закрытием вкладки.</p>
        <details class="demo"><summary>Посмотреть пример · 19 секунд</summary>
          <video controls playsinline preload="none" width="270" height="480" aria-label="Как составить заметку на примере корги Ричи">
            <source src="${base}visit.mp4" type="video/mp4">
          </video>
          <p>Ричи, корги, 4 года. Вчера вечером и сегодня утром лизал левую переднюю лапу после прогулки. Есть видео. Что ещё записать до следующего визита?</p>
        </details>
      </div><img src="${base}friends.svg" alt="" width="210"></div>
      <div class="workspace">
        <section class="inputs" aria-label="Наблюдения">
          ${fields.map(([title, example, rows], i) => `<label><b>${title}</b><textarea rows="${rows}" autocomplete="off" spellcheck="false" placeholder="${example}" id="field-${i}"></textarea></label>`).join("")}
        </section>
        <div><section class="paper">
          <small>VetAI · Заметка к приёму</small>
          <h2>Для ветеринара</h2>
          <p id="empty">Здесь появится текст вашей заметки. Можно также распечатать пустой бланк и заполнить его от руки.</p>
          <div id="preview" class="blank" tabindex="0">${fields.map(([title]) => `<div hidden><b>${title}</b><p></p></div>`).join("")}</div>
          <div class="actions"><button id="copy" disabled>Скопировать текст</button><button id="print">Печать / PDF</button></div>
          <span role="status"></span>
          <noscript>Для предпросмотра включите JavaScript. Для бумажного бланка выберите печать в меню браузера.</noscript>
          <a class="share" href="${base}VetAI-blank.pdf" download>Скачать пустой бланк PDF ↓</a><br>
          <a class="share" href="https://t.me/share/url?url=${encodeURIComponent(origin + visit.slug + '/?src=share')}&amp;text=${encodeURIComponent('Шаблон заметки к приёму у ветеринара')}">Поделиться пустым шаблоном ↗</a>
        </section>
        <section class="next"><h2>Остались вопросы?</h2>
          <p>Попросите ИИ помочь составить список вопросов врачу. Вставьте в чат только то, чем хотите поделиться. Уберите личные данные.</p>
          <a id="bot" class="open" href="${bot}note_web">Открыть VetAI в Telegram ↗</a>
          <p class="limit">Бесплатно · 10 запросов в день в бета-версии</p>
        </section></div>
      </div>
      <p class="note">Заметка помогает подготовиться к беседе с врачом. Если нужна срочная помощь, сразу обратитесь в клинику.</p>
      <footer><a href="${base}simptomy/">Как описать симптомы</a><a href="${base}dnevnik/">Дневник наблюдений ↗</a></footer>
    </main></div>`;
}
