# «Медлюкс» — редизайн сайту

Новий сайт медичної практики та стоматології «Медлюкс» (Коломия) на основі контенту https://medluks.com.
Збирається статичним генератором на Python і Jinja2. Готовий сайт лежить у `docs/` і може обслуговуватися будь-яким статичним хостингом (GitHub Pages, Nginx, Netlify, Cloudflare Pages).

Превʼю: https://nevnineug.github.io/medluks/. Його публікує workflow `.github/workflows/static.yml` при кожному push у `main`: він вивантажує вміст `docs/`, тож перед комітом перезберіть сайт.

## Структура

```
data/original.json      контент, витягнутий з оригінального сайту (послуги, ціни, команда, відгуки, галереї, правові тексти)
data/site.json          ручні дані: телефони, адреси, графіки, соцмережі, лікарі за напрямами, ціни на головній
src/templates/          Jinja2-шаблони (base, home, branch, services, service, team, profile, prices, education, contacts, legal, 404)
src/static/css/main.css дизайн-система: токени, компоненти, сітки, адаптив
src/static/js/main.js   меню, мегаменю, форма запису, маска телефону, пошук у прайсі, фільтр команди, галерея, мапи
src/static/js/config.js налаштування відправки заявок (див. нижче)
src/static/img, fonts   оптимізовані WebP-зображення, відео, логотип SVG, шрифт Manrope (кирилиця)
tools/build.py          генератор сайту -> docs/
tools/extract_original.py  парсер збережених HTML-сторінок оригіналу -> data/original.json
tools/prepare_assets.py конвертація медіа оригіналу у WebP та адаптивні розміри
```

## Збірка

Потрібні Python 3.10+ і пакети `jinja2`, `markupsafe` (а для `extract_original.py` ще `beautifulsoup4`, для `prepare_assets.py` — `Pillow` і `ffmpeg`).

```bash
pip install jinja2 markupsafe
```

```bash
python3 tools/build.py
```

Ця команда робить preview-збірку: сайт отримує `noindex`, `robots.txt` забороняє індексацію, а посилання розраховані на адресу https://nevnineug.github.io/medluks/. Базовий шлях для сторінки 404 задається змінною `SITE_BASE` (за замовчуванням `/medluks/`).

```bash
python3 tools/build.py --prod
```

Ця команда робить продакшн-збірку для домену medluks.com: сайт індексується, а sitemap і canonical ведуть на https://medluks.com.

Перегляд локально:

```bash
cd docs && python3 -m http.server 8000
```

## Заявки з форм — обовʼязково налаштувати

Сайт статичний, тому відправка заявок задається у `src/static/js/config.js` (після збірки файл буде в `docs/assets/js/config.js`):

```js
window.MEDLUKS_CONFIG = { leadEndpoint: 'https://…', leadMode: 'cors' };
```

`leadEndpoint` — адреса, що приймає POST із JSON (`name`, `phone`, `branch`, `service`, `doctor`, `comment`, `page`, `utm_*`). Підійде:
- власний бекенд;
- Google Apps Script;
- Make або Zapier webhook;
- Cloudflare Worker, що пересилає заявку в Telegram-бот або CRM.

Поки `leadEndpoint` порожній, заявка нікуди не надсилається. Після натискання «Записатися» відвідувач бачить екран «Майже готово» з кнопкою «Надіслати у Viber» (повідомлення заповнюється автоматично) і кнопкою дзвінка. Підключіть endpoint до запуску, щоб не втрачати ліди.

Кожна заявка також пушить подію `lead_submit` у `dataLayer` (для GTM, GA4 або Meta Pixel).

## Що свідомо не перенесено

- **Англійська версія** оригіналу: потребує окремого перекладу.
- **Сторінки «Педіатрія», «Психологія», «Сімейна медицина»**: на оригіналі вони порожні.
- **Telegram**: посилання на оригіналі не працювало.

Помилки оригіналу виправлено: картка «Дерматологія» вела на «Гінекологію».

URL збережено такими самими, як на medluks.com (`/medpractice/gastroenterology/`, `/dentistry/therapy/`, `/contacts/` тощо), тож при переїзді редиректи не потрібні.
