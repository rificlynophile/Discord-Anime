# Discord Anime Tracker 🔥

**Discord-Anime** adalah bot Discord + web panel berbasis Flask yang digunakan untuk:
- Memantau anime terbaru secara otomatis dari AniList API
- Menyediakan dashboard real-time dengan statistik & episode terkini
- Bisa digunakan bareng Discord bot atau hanya web panel

---

## 🚀 Fitur Utama

- ✅ Tracking anime secara otomatis (status: airing / completed / etc)
- 🌐 Web dashboard built-in dengan Flask
- 🧠 Mengambil data langsung dari AniList API Dan Jikan Sebagai Backup
- 📅 Hitung progress episode + tanggal update
- 🤖 Support integrasi dengan Discord bot (`discord.py`)

---

## 📦 Runtime Requirements

| Kebutuhan     | Versi        |
|---------------|--------------|
| Python        | 3.8+         |
| Flask         | ✅ Ya        |
| Discord.py    | ✅ Ya (opsional) |
| AniList Token | ✅ Ya (via .env) |
| Requests      | ✅ Ya        |
| Aiohttp       | ✅ Ya        |
| python-dotenv | ✅ Ya        |

---

## 📁 Struktur Proyek

Discord-Anime/
├── bot/
│ ├── episode_tracker.py
│ └── anilist_api_client.py
├── templates/
│ └── dashboard_new.html
├── .env.example
├── requirements.txt
├── web_panel.py
└── README.md

---

## 🛠️ Cara Instalasi

### 1. Clone Repo
git clone https://github.com/rificlynophile/Discord-Anime.git
cd Discord-Anime

### 2. Install Semua Dependensi
pip install -r requirements.txt

### 3. Konfigurasi Environment
cp .env.example .env

### ▶️ Cara Menjalankan
Jalankan Web Panel

python3 web_panel.py
(Opsional) Jalankan Bot Discord
Tambahkan bot logic di file bot/, lalu:

python3 bot/main.py

### 🌐 Dashboard Web
Web panel akan tampil di http://127.0.0.1:5000/

Dashboard berisi:

Judul anime, status, total episode
Progress nonton (%)
Gambar & info dari AniList

### 🤝 Kontribusi
Pull request terbuka!
Silakan fork repo ini, dan submit PR kalau ada perbaikan atau fitur tambahan.

### 📜 Lisensi
MIT License – bebas digunakan dan dikembangkan 🔓
