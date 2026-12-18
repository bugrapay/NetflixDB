# NetflixDB

*[English](README.md)*

Flask ve SQLite ile yazılmış, kullanıcı hesapları ve film kataloğu sunan küçük bir REST API. İlk sürümünü 2023'te backend öğrenirken yazdım, 2026'da güvenlik sorunlarını gidermek için yeniden düzenledim.

## Özellikler

- JSON Web Token ile kayıt ve giriş
- Özetlenerek (hash) saklanan parolalar; herkes yalnızca kendi hesabını değiştirebilir veya silebilir
- E-postayla parola sıfırlama: tek kullanımlık, 15 dakika geçerli kod
- Sekiz örnek filmle başlayan katalog

## Çalıştırma

```sh
pip install -r requirements.txt
python main.py
```

API `http://localhost:5000` adresinde çalışır. Veritabanı ilk çalıştırmada oluşur.

Uç noktalar ve ayarlar için [İngilizce README](README.md#endpoints) dosyasındaki tablolara bakabilirsin.

## Testler

```sh
pip install pytest
pytest
```

## Lisans

[MIT](LICENSE). Bu bir öğrenme projesidir, Netflix ile bağlantısı yoktur.
