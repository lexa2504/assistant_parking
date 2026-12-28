Всё на Render (Docker)
Добавьте в эту папку:
  hcnetsdk/   всё из lib Linux 64-bit SDK Hikvision
  spots.json  разметка, сделанная дома
  map.json и map.png (если есть карта)
Залейте в ПРИВАТНЫЙ репозиторий через git.
Render: New - Web Service - репозиторий - Language: Docker.
Environment - Secret Files - config.json (ваш config.json целиком, без раздела publish).
Разметка на Render закрыта: размечайте дома и отправляйте spots.json в репозиторий.
