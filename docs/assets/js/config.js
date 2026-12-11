/*
 * Налаштування сайту «Медлюкс».
 *
 * leadEndpoint — адреса, куди надсилаються заявки з форм запису (POST, JSON).
 *   Поля заявки: name, phone, branch (medpractice|dentistry), branch_name, service, doctor,
 *   comment, page, page_title, sent_at, utm_* (якщо є).
 *   Підійде будь-який вебхук: CRM, Make/Zapier, Google Apps Script, власний бекенд,
 *   або серверна функція, що пересилає заявку в Telegram.
 *   Поки адресу не вказано, після заповнення форми пацієнту пропонується надіслати
 *   заявку у Viber (з уже заповненим текстом) або зателефонувати.
 *
 * leadMode — режим fetch: 'cors' (за замовчуванням) або 'no-cors' для вебхуків без CORS.
 */
window.MEDLUKS_CONFIG = {
  leadEndpoint: '',
  leadMode: 'cors'
};
