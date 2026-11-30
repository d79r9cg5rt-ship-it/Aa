<?php
/*
 * Yedisu Aksu Kampüsü · ön kayıt formu alıcısı
 * Formdan gelen başvuruyu okulun e-posta adresine gönderir. Veritabanı kullanmaz,
 * başvuruyu sunucuda saklamaz. PHP'nin mail() işlevini kullanır; hosting'de e-posta
 * gönderimi açık olmalıdır (WordPress çalışan sunucularda genellikle açıktır).
 */
declare(strict_types=1);

const ALICI = '99955396@meb.k12.tr';          // başvuruların gideceği adres
const GONDEREN = 'no-reply@yedisuokullari.k12.tr'; // sunucunun kendi alan adından bir adres olmalı
const BOLUMLER = ['Elektronik Haberleşme', 'Hemşire Yardımcılığı', 'Karar vermedim'];

header('Content-Type: application/json; charset=utf-8');
header('X-Content-Type-Options: nosniff');

function cevap(int $kod, array $veri): void {
    http_response_code($kod);
    echo json_encode($veri, JSON_UNESCAPED_UNICODE);
    exit;
}

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    cevap(405, ['ok' => false, 'hata' => 'Yalnızca form gönderimi kabul edilir.']);
}

// Bot tuzağı: gerçek ziyaretçi bu alanı görmez ve boş bırakır.
if (!empty($_POST['web'] ?? '')) {
    cevap(200, ['ok' => true]);
}

// Basit hız sınırı: aynı IP'den 60 saniyede bir başvuru.
$ip = $_SERVER['REMOTE_ADDR'] ?? 'yok';
$kilit = sys_get_temp_dir() . '/yedisu_form_' . hash('sha256', $ip);
if (is_file($kilit) && time() - (int) @filemtime($kilit) < 60) {
    cevap(429, ['ok' => false, 'hata' => 'Lütfen bir dakika sonra tekrar deneyin.']);
}

function alan(string $ad, int $max = 120): string {
    $d = trim((string) ($_POST[$ad] ?? ''));
    $d = preg_replace('/[\r\n\t]+/u', ' ', $d) ?? '';   // e-posta başlığı enjeksiyonunu önler
    return mb_substr($d, 0, $max);
}

$ogrenci = alan('ogrenci');
$veli    = alan('veli');
$telefon = alan('telefon', 30);
$okul    = alan('okul');
$bolum   = alan('bolum', 40);
$onay    = ($_POST['onay'] ?? '') !== '';

$hatalar = [];
if ($ogrenci === '') $hatalar[] = 'ogrenci';
if ($veli === '') $hatalar[] = 'veli';
if (strlen(preg_replace('/\D/', '', $telefon) ?? '') < 10) $hatalar[] = 'telefon';
if (!in_array($bolum, BOLUMLER, true)) $hatalar[] = 'bolum';
if (!$onay) $hatalar[] = 'onay';
if ($hatalar) {
    cevap(422, ['ok' => false, 'hata' => 'Eksik veya hatalı alanlar var.', 'alanlar' => $hatalar]);
}

$govde = "Web sitesinden yeni ön kayıt başvurusu\n\n"
    . "Öğrenci: $ogrenci\n"
    . "Veli: $veli\n"
    . "Telefon: $telefon\n"
    . 'Okulu / sınıfı: ' . ($okul !== '' ? $okul : '-') . "\n"
    . "Bölüm: $bolum\n"
    . 'KVKK onayı: verildi (' . date('d.m.Y H:i') . ")\n";

$konu = '=?UTF-8?B?' . base64_encode('Ön kayıt başvurusu: ' . $ogrenci) . '?=';
$basliklar = implode("\r\n", [
    'From: Yedisu Web Sitesi <' . GONDEREN . '>',
    'Content-Type: text/plain; charset=UTF-8',
    'Content-Transfer-Encoding: 8bit',
    'MIME-Version: 1.0',
]);

if (!@mail(ALICI, $konu, $govde, $basliklar)) {
    cevap(502, ['ok' => false, 'hata' => 'Başvuru şu an iletilemedi.']);
}
@touch($kilit);
cevap(200, ['ok' => true]);
