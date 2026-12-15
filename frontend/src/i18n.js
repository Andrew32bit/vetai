/**
 * Bilingual support: Russian (default) + English.
 * Language detected from Telegram WebApp.initDataUnsafe.user.language_code.
 */

const translations = {
  ru: {
    // App
    connecting: "Podklyuchaemsya...",
    connectingDisplay: "Подключаемся...",

    // HomePage
    greeting: "Привет",
    healthQuestion: "Как здоровье вашего питомца?",
    betaBanner: "Бета — бесплатно! Использовано:",
    photoCheckTitle: "Проверка по фото",
    photoCheckDesc: "Сфотографируйте проблемную область",
    labUploadTitle: "Анализы и УЗИ",
    labUploadDesc: "AI расшифрует анализы, УЗИ, рентген",
    symptomChatTitle: "Описать симптомы",
    symptomChatDesc: "Чат с ИИ-помощником",
    dailyTipTitle: "Совет дня",
    dailyTipText: "Регулярно проверяйте уши питомца — покраснение или запах могут указывать на отит. Загрузите фото для быстрой проверки!",
    feedbackButton: "Оставить отзыв или предложение",
    feedbackTitle: "Обратная связь",
    feedbackPlaceholder: "Напишите ваш отзыв, вопрос или предложение...",
    feedbackSend: "Отправить",
    feedbackCancel: "Отмена",
    feedbackThanks: "Спасибо за отзыв!",

    // Growth: streak / invite / trust / share
    streakDaysLabel: "дней подряд",
    streakStart: "Начните серию — проверьте питомца сегодня 🔥",
    inviteTitle: "Пригласите друга",
    inviteDesc: "За каждого друга +5 запросов в день. Для вас и друга — бесплатно.",
    inviteButton: "Пригласить друга",
    inviteCountLabel: "Уже приглашено:",
    trustCheckedSuffix: "проверок здоровья питомцев",
    shareResult: "Поделиться результатом",
    inviteShareText: "🐾 В VetAI можно разобрать анализы, показать фото или описать симптомы питомца. Бесплатно в Telegram.",
    shareResultSuffix: "Предварительный разбор в VetAI 🐾",
    activationTitle: "Проверьте питомца прямо сейчас 🐾",
    activationDesc: "Сфотографируйте кожу, глаза или уши — VetAI даст предварительную оценку. Бесплатно.",
    activationCta: "Проверить по фото",
    onboardingSkip: "Пропустить",

    // ChatPage
    chatTitle: "Чат с ИИ-помощником",
    chatClear: "Очистить",
    chatInitialMessage: "Здравствуйте! Я ИИ-помощник VetAI. Опишите симптомы вашего питомца, и я помогу разобраться. Что вас беспокоит?",
    chatPlaceholder: "Опишите симптомы...",
    chatLimitExhausted: "Дневной лимит исчерпан. Попробуйте завтра.",
    chatError: "Извините, произошла ошибка. Попробуйте ещё раз.",
    serverOverloaded: "Сервис временно недоступен. Повторите попытку через несколько минут.",
    chatRecommendation: "Рекомендация",
    chatFindClinic: "Найти клинику на карте",

    // PhotoUploadPage
    photoTitle: "Проверка по фото",
    photoSubtitle: "Загрузите фото питомца, снимок УЗИ, рентген или МРТ. AI проанализирует и даст оценку.",
    photoUploadButton: "Загрузить фото / снимок",
    photoCameraOrGallery: "Камера, галерея или файл",
    photoComplaintPlaceholder: "Опишите проблему (необязательно)",
    photoAnalyzing: "Анализируем...",
    photoCheck: "Проверить",
    photoLimitExhausted: "Дневной лимит исчерпан. Попробуйте завтра.",
    photoNoAnimal: "Животное не найдено",
    photoNoAnimalDesc: "Пожалуйста, загрузите фото вашего питомца",
    photoUrgent: "Срочно",
    photoAttention: "Внимание",
    photoNormal: "Низкая срочность",
    photoConfidence: "Уверенность",
    // Hints
    hints: [
      "чешется", "рана", "опухоль/шишка", "выпадает шерсть",
      "покраснение", "гноится", "хромает", "отёк",
      "перхоть", "корки", "пятна", "облысение",
      "слезятся глаза", "воспаление уха", "неприятный запах",
      "появилось недавно", "не заживает", "увеличивается",
      "после еды", "после прогулки", "после укуса", "после купания",
      "снимок УЗИ", "рентген", "МРТ",
    ],

    // LabResultsPage
    labTitle: "Анализы и снимки",
    labSubtitle: "Загрузите бланк или снимок. В PDF читается только первая страница. Закройте личные данные.",
    labFilePrompt: "Фото, PDF анализов или снимок УЗИ/рентген",
    labRecognizing: "Распознаём...",
    labDecode: "Расшифровать",
    labLimitExhausted: "Дневной лимит исчерпан. Попробуйте завтра.",
    labValues: "Распознанные строки",
    labCompare: "Сверьте цифры и единицы с бланком. Автоматически сравниваем только числа с двумя явными границами в той же строке.",
    labUnreadable: "Не удалось прочитать бланк или снимок. Проверьте файл и попробуйте ещё раз.",
    labAnomalies: "За пределами интервала на бланке",
    labDiagnosis: "Предварительный диагноз",
    labConclusion: "Заключение AI",
    labDisclaimer: "Результаты AI носят предварительный характер. Обратитесь к ветеринарному врачу для точного диагноза.",

    // HistoryPage
    historyTitle: "История проверок",
    historyLoading: "Загрузка...",
    historyEmpty: "Пока пусто",
    historyEmptyDesc: "Здесь будут сохраняться результаты проверок вашего питомца",
    historyPhoto: "Фото",
    historyLab: "Анализы",
    historyChat: "Чат",
    historyEmergency: "Экстренно",
    historyUrgent: "Срочно",
    historyAttention: "Внимание",
    historyNormal: "Низкая срочность",
    historyDescription: "Описание:",
    historyRecommendation: "Рекомендация:",
    historyConfidence: "Уверенность:",
    historySummary: "Итог:",
    historyAnomalies: "Отклонения:",

    // OnboardingPage
    onboardingWelcomeDesc: "Поможем разобрать анализы, описать симптомы или подготовить вопросы ветеринару.",
    onboardingStart: "Начать",
    onboardingPetQuestion: "Кто ваш питомец?",
    onboardingCat: "Кошка",
    onboardingDog: "Собака",
    onboardingPetDetails: "Имя, порода и город (необязательно)",
    onboardingPetName: "Имя питомца",
    onboardingBreed: "Порода (необязательно)",
    onboardingCity: "Город",
    onboardingNext: "Далее",
    onboardingBetaTitle: "Бета-версия — все функции бесплатны!",
    onboardingDailyLimit: "Дневной лимит:",
    onboardingDailyLimitDesc: "Бесплатно в бете · 10 запросов в день",
    onboardingBetaNote: "После завершения бета-тестирования будет введена платная подписка",
    onboardingStartUsing: "Начать использовать",
    onboardingDisclaimer: "ИИ может ошибаться. VetAI не ставит диагноз и не назначает лечение. Обсудите результат с ветеринаром. Запросы передаются провайдерам ИИ, история сохраняется в VetAI. Уберите личные данные.",
    onboardingRetry: "Не удалось сохранить данные. Попробуйте ещё раз.",
    onboardingSaving: "Сохраняем…",
    ratingPrompt: "Оцените результат:",
    ratingThanks: "Спасибо за оценку!",

    // BottomNav
    navHome: "Главная",
    navPhoto: "Фото",
    navLab: "Анализы/УЗИ",
    navChat: "Чат",
    navHistory: "История",
  },

  en: {
    // App
    connecting: "Connecting...",
    connectingDisplay: "Connecting...",

    // HomePage
    greeting: "Hello",
    healthQuestion: "How is your pet feeling?",
    betaBanner: "Beta — free! Used:",
    photoCheckTitle: "Photo Check",
    photoCheckDesc: "Take a photo of the problem area",
    labUploadTitle: "Lab Results & Scans",
    labUploadDesc: "AI interprets labs, ultrasound, X-ray",
    symptomChatTitle: "Describe Symptoms",
    symptomChatDesc: "Chat with AI veterinarian",
    dailyTipTitle: "Daily Tip",
    dailyTipText: "Regularly check your pet's ears — redness or odor may indicate otitis. Upload a photo for a quick check!",
    feedbackButton: "Leave feedback or suggestion",
    feedbackTitle: "Feedback",
    feedbackPlaceholder: "Write your feedback, question, or suggestion...",
    feedbackSend: "Send",
    feedbackCancel: "Cancel",
    feedbackThanks: "Thank you for your feedback!",

    // Growth: streak / invite / trust / share
    streakDaysLabel: "day streak",
    streakStart: "Start a streak — check your pet today 🔥",
    inviteTitle: "Invite a friend",
    inviteDesc: "Get +5 daily requests for every friend. Free for you and them.",
    inviteButton: "Invite a friend",
    inviteCountLabel: "Invited so far:",
    trustCheckedSuffix: "pet health checks",
    shareResult: "Share result",
    inviteShareText: "🐾 Free AI vet in Telegram: check your pet's health by photo, lab results or symptoms",
    shareResultSuffix: "Checked with VetAI — a free AI vet 🐾",
    activationTitle: "Check your pet right now 🐾",
    activationDesc: "Take a photo of skin, eyes or ears — VetAI gives a preliminary assessment. Free.",
    activationCta: "Check by photo",
    onboardingSkip: "Skip",

    // ChatPage
    chatTitle: "AI Vet Chat",
    chatClear: "Clear",
    chatInitialMessage: "Hello! I'm VetAI, your AI veterinarian. Describe your pet's symptoms and I'll help you figure it out. What concerns you?",
    chatPlaceholder: "Describe symptoms...",
    chatLimitExhausted: "Daily limit exhausted. Try again tomorrow.",
    chatError: "Sorry, an error occurred. Please try again.",
    serverOverloaded: "Service unavailable. Please try again in a few minutes.",
    chatRecommendation: "Recommendation",
    chatFindClinic: "Find a clinic on the map",

    // PhotoUploadPage
    photoTitle: "Photo Check",
    photoSubtitle: "Upload a pet photo, ultrasound, X-ray, or MRI scan. AI will analyze and assess.",
    photoUploadButton: "Upload Photo / Scan",
    photoCameraOrGallery: "Camera, gallery, or file",
    photoComplaintPlaceholder: "Describe the problem (optional)",
    photoAnalyzing: "Analyzing...",
    photoCheck: "Check",
    photoLimitExhausted: "Daily limit exhausted. Try again tomorrow.",
    photoNoAnimal: "No animal found",
    photoNoAnimalDesc: "Please upload a photo of your pet",
    photoUrgent: "Urgent",
    photoAttention: "Attention",
    photoNormal: "Low urgency",
    photoConfidence: "Confidence",
    // Hints
    hints: [
      "itching", "wound", "lump/bump", "hair loss",
      "redness", "discharge", "limping", "swelling",
      "dandruff", "scabs", "spots", "bald patches",
      "watery eyes", "ear inflammation", "bad smell",
      "appeared recently", "not healing", "getting bigger",
      "after eating", "after a walk", "after a bite", "after bathing",
      "ultrasound", "X-ray", "MRI",
    ],

    // LabResultsPage
    labTitle: "Lab Results & Scans",
    labSubtitle: "Upload a report or scan. Only the first PDF page is read. Remove personal details.",
    labFilePrompt: "Photo, PDF of lab results or ultrasound/X-ray scan",
    labRecognizing: "Recognizing...",
    labDecode: "Interpret",
    labLimitExhausted: "Daily limit exhausted. Try again tomorrow.",
    labValues: "Recognized rows",
    labCompare: "Check values and units against the report. Only numeric results with two explicit bounds in the same row are compared.",
    labUnreadable: "Could not read the report or scan. Check the file and try again.",
    labAnomalies: "Outside the printed range",
    labDiagnosis: "Preliminary Diagnosis",
    labConclusion: "AI Conclusion",
    labDisclaimer: "AI results are preliminary. Consult a veterinarian for an accurate diagnosis.",

    // HistoryPage
    historyTitle: "Check History",
    historyLoading: "Loading...",
    historyEmpty: "Nothing yet",
    historyEmptyDesc: "Your pet's check results will be saved here",
    historyPhoto: "Photo",
    historyLab: "Lab Results",
    historyChat: "Chat",
    historyEmergency: "Emergency",
    historyUrgent: "Urgent",
    historyAttention: "Attention",
    historyNormal: "Low urgency",
    historyDescription: "Description:",
    historyRecommendation: "Recommendation:",
    historyConfidence: "Confidence:",
    historySummary: "Summary:",
    historyAnomalies: "Anomalies:",

    // OnboardingPage
    onboardingWelcomeDesc: "Get help reading lab reports, describing symptoms or preparing questions for your vet.",
    onboardingStart: "Get Started",
    onboardingPetQuestion: "What is your pet?",
    onboardingCat: "Cat",
    onboardingDog: "Dog",
    onboardingPetDetails: "Name, breed and city (optional)",
    onboardingPetName: "Pet name",
    onboardingBreed: "Breed (optional)",
    onboardingCity: "City",
    onboardingNext: "Next",
    onboardingBetaTitle: "Beta — all features are free!",
    onboardingDailyLimit: "Daily limit:",
    onboardingDailyLimitDesc: "Free during beta · 10 requests a day",
    onboardingBetaNote: "A paid subscription will be introduced after the beta period ends",
    onboardingStartUsing: "Start Using",
    onboardingDisclaimer: "AI can make mistakes. VetAI does not diagnose or prescribe treatment. Discuss results with your vet. Requests go to AI providers and history is saved in VetAI. Remove personal details.",
    onboardingRetry: "Could not save your details. Please try again.",
    onboardingSaving: "Saving…",
    ratingPrompt: "Rate the result:",
    ratingThanks: "Thank you for your rating!",

    // BottomNav
    navHome: "Home",
    navPhoto: "Photo",
    navLab: "Lab/Scans",
    navChat: "Chat",
    navHistory: "History",
  },
};

/**
 * Get the current language from localStorage.
 * @returns {"ru" | "en"}
 */
export function getLang() {
  return localStorage.getItem("vetai_language") || "ru";
}

/**
 * Get a translation string by key.
 * @param {string} key
 * @returns {string}
 */
export function t(key) {
  const lang = getLang();
  return translations[lang]?.[key] ?? translations.ru[key] ?? key;
}

export default translations;
