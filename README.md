# Radar NZF & Amonia

Web monitoring kelanjutan kajian Team Ammonite (DBTC-IKMS 2026). Isinya:

- Status IMO Net-Zero Framework (NZF)
- Early warning system (EWS) dengan 10 indikator
- Peta risiko
- Update terhadap paper
- Strategi countermeasure
- Berita yang diperbarui otomatis setiap pagi

Semua komponen gratis: **GitHub Pages** untuk hosting dan **GitHub Actions** untuk mengambil berita.

## Cara memasang (sekitar 10 menit)

> Penting: **jangan unggah file .zip**. GitHub tidak membongkar zip, jadi `index.html` harus terlihat langsung di halaman depan repository.

1. **Repository harus Public.** Akun GitHub gratis hanya bisa menjalankan Pages dari repository Public.
   Untuk repository yang sudah ada: **Settings** → gulir ke paling bawah (**Danger Zone**) → **Change repository visibility** → **Change to public** → konfirmasi.
2. **Unggah isi folder.** Di halaman repository klik **Add file → Upload files**. Buka folder `radar-nzf` di File Explorer, pilih **semua isinya** (`index.html`, `README.md`, `.nojekyll`, folder `assets`, `data`, `scripts`), lalu seret ke halaman GitHub. Jangan seret folder `radar-nzf` itu sendiri. Klik **Commit changes**.
3. **Buat file workflow berita otomatis.** Klik **Add file → Create new file**. Di kotak nama file ketik `.github/workflows/update-news.yml` (tanda `/` otomatis membuat folder). Tempel isi workflow (lihat bagian *Isi workflow* di bawah), lalu **Commit changes**.
4. **Aktifkan Pages.** **Settings** → menu kiri **Pages** → *Build and deployment* → *Source*: **Deploy from a branch** → *Branch*: **main** dan **/ (root)** → **Save**. Tunggu 1–2 menit, lalu buka `https://<username>.github.io/<nama-repo>/`.
5. **Izinkan workflow menyimpan berita.** **Settings** → menu kiri **Actions → General** → bagian *Workflow permissions* → pilih **Read and write permissions** → **Save**.
6. **Jalankan pertama kali.** Tab **Actions** → pilih **Update berita harian** → **Run workflow**. Setelah itu workflow berjalan otomatis setiap hari pukul 06:17 WITA.

### Isi workflow (`.github/workflows/update-news.yml`)

```yaml
name: Update berita harian

on:
  schedule:
    # 06:17 WITA (22:17 UTC) setiap hari
    - cron: "17 22 * * *"
  workflow_dispatch: {}

permissions:
  contents: write

jobs:
  update:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Ambil & tag berita
        run: python scripts/fetch_news.py
      - name: Commit bila ada perubahan
        run: |
          git config user.name "nzf-radar-bot"
          git config user.email "actions@users.noreply.github.com"
          git add data/news.json
          git diff --cached --quiet || git commit -m "Update berita $(date -u +%Y-%m-%d)"
          git push
```

## Cara memperbarui isi

| Yang diubah | File | Kapan |
|---|---|---|
| Status EWS, pembacaan, pemicu | `data/dashboard.json` → `indicators` | Setiap ada milestone (MEPC, harga, order kapal) |
| Skor risiko (kemungkinan `l`, dampak `i`) | `data/dashboard.json` → `risks` | Saat penilaian tim berubah |
| Baseline paper | `data/dashboard.json` → `paper_claims` | Setelah paper final diekstrak |
| Strategi | `data/dashboard.json` → `strategies` | Saat ada keputusan atau usulan baru |
| Kata kunci berita | `scripts/fetch_news.py` → `QUERIES`, `NEG`, `POS` | Bila berita kurang relevan |
| Kata kunci risiko | `data/dashboard.json` → `risks[].kw` | Bila tag otomatis meleset |

File bisa diedit langsung di GitHub: buka file, klik ikon pensil, lalu **Commit changes**.
Berita dengan `"curated": true` di `data/news.json` tidak pernah dihapus oleh skrip otomatis.

## Menjalankan di komputer sendiri

```
python scripts/fetch_news.py      # ambil berita (butuh internet)
python -m http.server 8000        # lalu buka http://localhost:8000
```

Halaman memuat data lewat `fetch()`, jadi tidak bisa dibuka dengan klik ganda pada `index.html`. Gunakan server lokal atau GitHub Pages.

## Privasi

Repo publik berarti siapa pun yang tahu alamatnya bisa melihat dashboard. Isi saat ini hanya berasal dari sumber publik. Sebelum memasukkan angka internal (misalnya baseline paper atau data armada), pertimbangkan dua pilihan:
- simpan angka internal di luar repo, atau
- pakai hosting yang mendukung repo privat, misalnya Cloudflare Pages yang gratis dan bisa terhubung ke repo GitHub privat. Untuk berita otomatis, workflow GitHub Actions tetap jalan di repo privat dengan kuota menit gratis.

## Lisensi pihak ketiga

Ikon dari [Lucide](https://lucide.dev) (ISC License), disertakan di `assets/`.
