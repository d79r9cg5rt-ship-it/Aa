// Mobil menü
const toggle = document.querySelector('.nav-toggle');
const nav = document.getElementById('menu');
toggle.addEventListener('click', () => {
  const open = nav.classList.toggle('is-open');
  toggle.setAttribute('aria-expanded', open);
  toggle.setAttribute('aria-label', open ? 'Menüyü kapat' : 'Menüyü aç');
});
nav.addEventListener('click', (e) => {
  if (e.target.tagName === 'A') {
    nav.classList.remove('is-open');
    toggle.setAttribute('aria-expanded', 'false');
  }
});

// Aktif menü bağlantısı
const links = [...nav.querySelectorAll('a[href^="#"]:not(.btn)')];
const sections = links.map((a) => document.querySelector(a.getAttribute('href'))).filter(Boolean);
const spy = new IntersectionObserver((entries) => {
  entries.forEach((en) => {
    if (en.isIntersecting) {
      links.forEach((a) => a.classList.toggle('is-active', a.getAttribute('href') === '#' + en.target.id));
    }
  });
}, { rootMargin: '-45% 0px -50% 0px' });
sections.forEach((s) => spy.observe(s));

// Kaydırınca beliren içerik
const revealTargets = document.querySelectorAll('.section__head, .dept, .feature, .steps article, .news__item, .guide a, .split > *, .contact > *');
const reveal = new IntersectionObserver((entries) => {
  entries.forEach((en) => {
    if (en.isIntersecting) { en.target.classList.add('is-visible'); reveal.unobserve(en.target); }
  });
}, { threshold: 0.12 });
revealTargets.forEach((el) => { el.classList.add('reveal'); reveal.observe(el); });

// Yıl
document.getElementById('yil').textContent = new Date().getFullYear();

// Ön kayıt formu: doğrulama + e-posta istemcisiyle gönderim
// (Sunucu tarafı form servisi eklenene kadar mailto ile çalışır.)
const form = document.getElementById('kayit-formu');
const status = form.querySelector('.form__status');
form.addEventListener('submit', (e) => {
  e.preventDefault();
  let valid = true;
  form.querySelectorAll('[required]').forEach((el) => {
    const ok = el.type === 'checkbox' ? el.checked : el.value.trim() !== '' && el.checkValidity();
    el.classList.toggle('is-invalid', !ok);
    if (!ok) valid = false;
  });
  const tel = form.telefon.value.replace(/\D/g, '');
  if (tel && tel.length < 10) { form.telefon.classList.add('is-invalid'); valid = false; }

  if (!valid) {
    status.textContent = 'Lütfen işaretli alanları kontrol edin.';
    status.className = 'form__status err';
    return;
  }
  const d = Object.fromEntries(new FormData(form));
  const body = [
    `Öğrenci: ${d.ogrenci}`,
    `Veli: ${d.veli}`,
    `Telefon: ${d.telefon}`,
    `E-posta: ${d.eposta || '-'}`,
    `Bölüm: ${d.bolum}`,
    '',
    d.mesaj || '',
  ].join('\n');
  window.location.href = `mailto:99955396@meb.k12.tr?subject=${encodeURIComponent('Ön Kayıt Başvurusu - ' + d.ogrenci)}&body=${encodeURIComponent(body)}`;
  status.textContent = 'Başvurunuz e-posta olarak hazırlandı; e-posta uygulamanızda Gönder\'e basın. Uygulama açılmadıysa 0242 426 25 07 numarasını arayabilirsiniz.';
  status.className = 'form__status ok';
});
