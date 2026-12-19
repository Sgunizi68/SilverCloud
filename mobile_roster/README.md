# SilverCloud Mobil Roster (Flutter - iOS & Android)

## Arka Plan Konum Takibi Sınırlamaları
- **Android:** `WorkManager` ile en az 15 dakikalık periyodik görev planlanır; pil optimizasyonu ve üretici kısıtlamaları nedeniyle tam 15 dakika garanti edilmez.
- **iOS:** `Core Location` ve `UIBackgroundModes (location, fetch)` kullanılır; işletim sistemi enerji yönetimi nedeniyle arka plan çalışma sıklığını dinamik olarak belirler.

## Derleme ve Yayınlama
### Android (AAB)
```bash
flutter build appbundle --release --dart-define=API_BASE_URL=https://YOUR_DOMAIN/api/v1
```
### iOS (App Store / TestFlight)
```bash
flutter build ipa --release --dart-define=API_BASE_URL=https://YOUR_DOMAIN/api/v1
```
İmza sertifikaları ve keystore dosyaları Git'e eklenmemelidir.
