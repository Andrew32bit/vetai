const fields = [...document.querySelectorAll(".inputs textarea")];
const preview = document.querySelector("#preview");
const rows = [...preview.children];
const copy = document.querySelector("#copy");
const statusLine = document.querySelector('[role="status"]');
const source = new URLSearchParams(location.search).get("src");
if (["kinologika", "iopet", "proanimals", "channel", "share", "video", "home", "guide", "diary", "shelter", "lab", "photo", "chat", "github", "app", "family", "print", "kotodetki", "fund4dogs"].includes(source)) {
  document.querySelector("#bot").href = "https://t.me/vetai_app_bot?startapp=src_note_" + source;
}

function refresh() {
  fields.forEach((field, i) => {
    const value = field.value.trim();
    rows[i].hidden = !value;
    rows[i].querySelector("p").textContent = value;
  });
  const blank = rows.every(row => row.hidden);
  copy.disabled = blank;
  preview.classList.toggle("blank", blank);
  document.querySelector("#empty").hidden = !blank;
  statusLine.textContent = "";
}

fields.forEach(field => field.addEventListener("input", refresh));
window.addEventListener("pageshow", refresh);
refresh();
copy.addEventListener("click", async () => {
  const text = rows.filter(row => !row.hidden).map(row =>
    row.querySelector("b").textContent + "\n" + row.querySelector("p").textContent
  ).join("\n\n");
  try {
    await navigator.clipboard.writeText(text);
    statusLine.textContent = "Заметка скопирована";
  } catch {
    window.getSelection().selectAllChildren(preview);
    statusLine.textContent = "Текст выделен. Выберите «Копировать» в меню устройства.";
  }
});
document.querySelector("#print").addEventListener("click", () => window.print());

const demo = document.querySelector(".demo");
demo.addEventListener("toggle", () => {
  if (!demo.open) demo.querySelector("video").pause();
});
