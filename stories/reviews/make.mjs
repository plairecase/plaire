// Отзыв с plaire.eu/pages/reviews → картинка 1080×1920 для TikTok Stories / Highlights.
//   node stories/reviews/make.mjs --list              все отзывы с номерами (1 = самый новый)
//   node stories/reviews/make.mjs                     сторис из самого нового отзыва
//   node stories/reviews/make.mjs --pick 2,3          сторис из отзывов 2 и 3
//   node stories/reviews/make.mjs --all               все отзывы
// Дополнительно: --fresh  (не брать страницу из 10-минутного кэша), --photos 1  (какие фото брать, по порядку), --focus 30%  (какую часть фото держать в кадре по высоте)
import { execFileSync } from 'node:child_process';
import { mkdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const { chromium } = createRequire(import.meta.url)('playwright');
const here = dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const has = name => args.includes(name);
const opt = (name, fallback) => (has(name) ? args[args.indexOf(name) + 1] : fallback);

const PAGE = 'https://plaire.eu/pages/reviews';
const local = opt('--html');                       // сохранённая страница: только для тестов
const out = opt('--out', join(here, 'out'));
const focus = opt('--focus', '50%');

// curl, а не fetch: он сам учитывает прокси облачной сессии. Магазин на частые запросы отвечает 429, поэтому ждём и повторяем
const get = url => execFileSync('curl', ['-sSfL', '--retry', '3', '--retry-delay', '20', '--max-time', '40', '-A', 'plaire-stories', url], { maxBuffer: 4e7 });
const allowed = url => /^https:\/\/(review-images\.judgeme\.com|plaire\.eu|cdn\.shopify\.com)\//.test(url) || (local && url.startsWith('file:'));
const image = url => {
  if (!allowed(url)) throw new Error('Чужой адрес картинки: ' + url);
  const data = get(url);
  const type = data[0] === 0x89 ? 'png' : data.subarray(8, 12).toString() === 'WEBP' ? 'webp' : 'jpeg';
  return `data:image/${type};base64,${data.toString('base64')}`;
};
const save = (file, data) => { mkdirSync(dirname(file), { recursive: true }); writeFileSync(file, data); return file; };
const font = weight => `data:font/ttf;base64,${readFileSync(join(here, 'fonts', `Poppins-${weight}.ttf`)).toString('base64')}`;

// Страницу держим 10 минут, чтобы --list и следующая команда не дёргали сайт дважды
const cache = join(here, 'out', '.page.html');
const fresh = () => { try { return Date.now() - statSync(cache).mtimeMs < 600_000; } catch { return false; } };
const html = readFileSync(local ?? (fresh() && !has('--fresh') ? cache : save(cache, get(PAGE))), 'utf8');
const browser = await chromium.launch();
try {
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });

  const { reviews, logo } = await page.evaluate(({ html, base }) => {
    const doc = new DOMParser().parseFromString(html, 'text/html');   // скрипты страницы не выполняются
    const abs = src => new URL(src, base).href;
    const text = el => {
      if (!el) return '';
      el.querySelectorAll('br').forEach(br => br.replaceWith('\n'));
      return el.textContent.split('\n').map(line => line.trim()).filter(Boolean).join('\n');
    };
    return {
      logo: abs(doc.querySelector('.header__heading-logo')?.getAttribute('src') ?? ''),
      reviews: [...doc.querySelectorAll('.pr-entry')].map(entry => ({
        name: text(entry.querySelector('.pr-meta strong')),
        date: entry.querySelector('time')?.getAttribute('datetime') ?? '',
        stars: parseInt(entry.querySelector('.pr-stars')?.getAttribute('aria-label') ?? '', 10),
        body: [...entry.querySelectorAll('p')].map(text).filter(Boolean).join('\n'),
        color: text(entry.querySelector('.pr-item')).replace('↗', '').trim(),
        photos: [...entry.querySelectorAll('a.pr-shot')].map(a => abs(a.getAttribute('href'))),
      })).sort((a, b) => b.date.localeCompare(a.date)),
    };
  }, { html, base: PAGE });

  if (!reviews.length) throw new Error('На странице нет .pr-entry: разметка отзывов изменилась или сайт отдал не ту страницу.');
  const broken = reviews.find(r => !r.name || r.name === 'Customer' || !r.body || !(r.stars >= 1 && r.stars <= 5));
  if (broken) console.warn('ВНИМАНИЕ: отзыв прочитан не полностью:', JSON.stringify(broken));

  reviews.forEach((r, i) => console.log(`${i + 1}. ${r.date.slice(0, 10)}  ${r.name}  ${r.stars}/5  фото: ${r.photos.length}  ${r.color}  «${r.body.replace(/\n/g, ' ')}»`));
  if (!has('--list')) {
    const picks = has('--all') ? reviews.map((_, i) => i + 1) : String(opt('--pick', '1')).split(',').map(Number);
    const fontCss = [[500, 'Medium'], [600, 'SemiBold'], [700, 'Bold']]
      .map(([w, name]) => `@font-face{font-family:Poppins;font-weight:${w};src:url(${font(name)})}`).join('');
    const css = fontCss + readFileSync(join(here, 'story.css'), 'utf8');
    const logoUrl = new URL(logo);
    if (!local) logoUrl.searchParams.set('width', '800');
    const logoData = image(logoUrl.href);

    for (const n of picks) {
      const r = reviews[n - 1];
      if (!r) throw new Error(`Отзыва № ${n} нет, всего ${reviews.length}.`);
      const chosen = has('--photos') ? opt('--photos').split(',').map(i => r.photos[i - 1]).filter(Boolean).slice(0, 2) : r.photos.slice(0, 2);
      await page.setContent(`<!doctype html><meta charset="utf-8"><style>${css}</style>
        <div class="back"></div><div class="grain"></div>
        <main><div class="photos"></div><div class="copy"><div class="stars"></div><blockquote></blockquote><p class="who"><b></b><span></span></p></div>
        <footer><img alt=""><span>plaire.eu/pages/reviews</span></footer></main>`);
      const fit = await page.evaluate(async ({ r, photos, logo, focus }) => {
        const $ = s => document.querySelector(s);
        const plain = !photos.length;
        const kind = document.body.className = ['plain', 'single', 'pair'][photos.length];
        document.body.style.setProperty('--focus', focus);
        // Текст отзыва пришёл извне: только textContent, никакого innerHTML
        $('blockquote').textContent = r.body;
        $('.who b').textContent = r.name;
        $('.who span').textContent = r.color;
        $('.stars').innerHTML = [1, 2, 3, 4, 5].map(i => `<svg viewBox="0 0 24 24"${i > r.stars ? ' class="off"' : ''}><path d="M12 1.8l3.1 6.6 7.2.9-5.3 5 1.4 7.1L12 17.9l-6.4 3.5L7 14.3l-5.3-5 7.2-.9z"/></svg>`).join('');
        $('footer img').src = logo;
        for (const src of photos) { const img = new Image(); img.src = src; $('.photos').append(img); }
        await document.fonts.ready;
        await Promise.all([...document.images].map(img => img.decode()));
        // Самый крупный кегль, при котором карточка помещается под именем профиля. Фото уменьшаем, только если иначе никак
        const heights = { plain: [0], single: [800, 680, 560], pair: [600, 520, 440] }[kind];   // 600 = родная пропорция 3:4
        for (const height of heights) {
          document.body.style.setProperty('--photo', height + 'px');
          for (let size = { plain: 72, single: 58, pair: 68 }[kind]; size >= (height === heights.at(-1) ? 36 : 46); size -= 2) {
            document.body.style.setProperty('--size', size + 'px');
            const top = $('main').getBoundingClientRect().top;
            if (top < 150 || $('blockquote').scrollWidth > $('blockquote').clientWidth) continue;
            $('main').style.transform = `translateY(${-Math.max(0, Math.round((top - 190) / 2))}px)`;   // короткую карточку поднимаем к центру
            return size;
          }
        }
        return 0;
      }, { r, photos: chosen.map(image), logo: logoData, focus });
      if (!fit) {
        console.error(`№ ${n} (${r.name}): текст слишком длинный даже при 36 px. Картинка не сделана, спроси владельца, какую фразу взять.`);
        process.exitCode = 2;
        continue;
      }
      const slug = r.name.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-|-$/g, '') || 'review';
      const file = join(out, `${r.date.slice(0, 10)}-${slug}.jpg`);
      save(file, await page.screenshot({ type: 'jpeg', quality: 93 }));
      console.log(`готово: ${file}  (кегль ${fit}, фото ${chosen.length})`);
    }
  }
} finally {
  await browser.close();
}
