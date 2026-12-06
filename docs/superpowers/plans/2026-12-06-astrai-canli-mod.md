# AstrAI Canlı Mod (2. aşama) Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Arayüzden yeni bir hedef adı yazıp gerçek analizi ayrı bir süreçte başlatmak, gerçek adımları canlı izlemek, iptal edebilmek ve sonucu kalıcı "Live" hedefi olarak görmek.

**Architecture:** FastAPI (`api/main.py`) her canlı analiz için `python -m api.live_worker` sürecini başlatır (`api/live_jobs.py`). Çalışan, gerçek hattı (`api/pipeline_run.py`) çalıştırır, adımları iş başına bir JSON-satır dosyasına yazar, paketi atomik olarak `live/<slug>/package.json`'a koyar. Next.js arayüzü saniyede bir iş durumunu sorar; bitince sonuç demo sayfasıyla aynı bileşenlerle açılır.

**Tech Stack:** Python 3.14, FastAPI, subprocess; Next.js (App Router, TS), shadcn/ui (Command), Vitest; pytest.

**Spec:** `docs/superpowers/specs/2026-12-06-astrai-canli-mod-design.md` (önceki aşama: `docs/superpowers/specs/2026-12-05-astrai-web-arayuz-design.md`)

## Global Constraints

- Repo `C:\Users\bugra\Desktop\Tum Projeler\AstrAI`, dal `fix/astrai-dogrulama-duzeltmeleri`; push yok, ana dala birleştirme yok.
- API `127.0.0.1:8765`, Next `3000`; `cd web && npm run dev` ikisini birlikte başlatır.
- Gemini / dil modeli yok; canlı analiz hiçbir anahtar gerektirmez.
- Bilimsel hat değişmez; tek ekleme isteğe bağlı `progress` geri çağırması (varsayılan `None` → bugünkü davranış). `app.py`, `vetting.decide`, `demo/` dosyaları değişmez.
- `api/main.py` hafif kalır: bilim modüllerini (transit_analyzer, catalog_engine, vetting, lightkurve, pandas) içe aktarmaz.
- Canlı sonuçlar `live/` altında, git dışında; slug'lar `live-` önekli.
- Aynı anda tek canlı analiz; 20 dakika zaman aşımı; hata kodları: `not_found`, `network`, `cancelled`, `timeout`, `internal`. Traceback ve yerel yollar arayüze gitmez.
- İndirmeler iş başına geçici dizine yapılır ve iş bitince (başarı/hata/iptal) silinir; kalıcı disk < 1 GB.
- Adım kodları (sıra sabit): `star`, `download`, `search`, `checks`, `difference_image`, `fit`, `classify`, `note`. Adım durumları: `pending`, `running`, `done`, `skipped`.
- İlerleme gerçek: adım yalnızca hat o adıma girince/çıkınca değişir; yüzde ya da tahmini süre yok.
- Metinler nesnel (ölçüm, eşik, kural) ve EN + TR; emoji, pazarlama dili, "confirmed" yok; 1. aşamanın tasarım dili ve bileşenleri kullanılır.
- Commit mesajları `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` ile biter; yalnızca değişen dosyalar stage edilir.
- Python takımı: `PYTHONIOENCODING=utf-8 python -m pytest -q` (~10–15 dk, arka planda); web: `cd web && npm test && npm run typecheck && npm run lint && npm run build`.

## Review Focus

1. **İptal edilen iş süreç ağacını öldürmeli:** BLS kendi işlem havuzunu açıyor; Windows'ta yalnızca ana süreci öldürmek alt süreçleri ortada bırakır. Beklenen: iptal ve zaman aşımı tüm ağacı durdurur (`taskkill /T /F` ya da eşdeğeri), geçici dizin silinir, yarım paket yazılmaz. → Task 3 testi (alt süreç açan sahte çalışan).
2. **Çalışan süreç yarıda çökerse** (istisna ya da çıkış kodu ≠ 0, `done` olayı yok): iş `failed` + `internal`, `live/<slug>/` önceki sonucu (varsa) bozulmadan kalır. → Task 2 ve Task 3 testleri.
3. **Arka arkaya iki başlatma:** ikincisi 409 + çalışan işin `job_id`'si; ilk iş tamamlandıktan sonra yeni başlatma kabul edilir. → Task 4 testi.
4. **Düşmanca / geçersiz hedef adı** (`../x`, 41+ karakter, `;`, satır sonu, boş): 422, hiçbir süreç başlamaz, dosya sistemi değişmez. → Task 4 testi.
5. **API yeniden başlarsa** çalışan iş bellekte kaybolur: `GET /api/live/{id}` 404 döner, arayüz "job not found" der ve hedef listesine döner; tamamlanmış canlı sonuçlar diskten yine listelenir. → Task 4 ve Task 6 testleri.

---

## Dosya yapısı

```
target_names.py            normalize_target_name (catalog_engine'den taşınır; catalog_engine yeniden dışa verir) + live_slug
transit_analyzer.py        analyze_target / analyze_segments: progress parametresi
api/pipeline_run.py        run_pipeline(query, progress=None) — build_demo ve çalışan sürecin ortak hattı
api/package.py             build_package(..., mode="recorded")
api/live_worker.py         çalışan süreç (CLI): hat + olay dosyası + atomik yazma + geçici önbellek
api/live_jobs.py           LiveJobs: süreç başlatma, olay okuma, durum, iptal, zaman aşımı
api/main.py                /api/live uç noktaları; /api/targets demo+canlı; canlı paket/dosya sunumu
scripts/build_demo.py      _run_pipeline yerine api.pipeline_run.run_pipeline
web/lib/types.ts, api.ts   LiveJob, StepCode, startLive/getLiveJob/cancelLive; DemoTarget.source; Health.live
web/components/analysis/target-picker.tsx   "Analyze … live" girişi
web/app/(site)/live/[jobId]/page.tsx + web/components/live/*   ilerleme ekranı
web/components/analysis/run-live-button.tsx  "Run again" / "Run live anyway"
```

---

### Task 1: Hatta adım bildirimi ve ortak hat çağrısı

**Files:**
- Create: `target_names.py`, `api/pipeline_run.py`, `tests/test_progress_events.py`
- Modify: `catalog_engine.py` (normalize_target_name `target_names`'tan içe aktarılır, adı aynı kalır), `transit_analyzer.py` (`analyze_target`, `analyze_segments`), `scripts/build_demo.py` (`_run_pipeline` → `run_pipeline`)

**Interfaces:**
- Produces:
  - `target_names.normalize_target_name(name: str) -> str` (davranış birebir aynı), `target_names.live_slug(name: str) -> str` = `"live-" + re.sub(r"[^a-z0-9]+", "-", normalize_target_name(name).lower()).strip("-")`.
  - `analyze_target(target_name, stellar_data=None, fast=False, progress=None)`, `analyze_segments(..., progress=None)`; `progress(code: str, state: str)` — `state` ∈ {`start`, `done`, `skipped`}.
  - Hattın bildirdiği kodlar: `download` (analyze_target, fetch_light_curves çevresi), `search` (temizleme + BLS + ek sinyaller), `checks` (centroid/tek-çift/ikincil), `difference_image` (centroid_provider çağrısı; sağlayıcı yoksa `skipped`), `fit` (MCMC + türetilen nicelikler). Sinyal yoksa `checks`, `difference_image`, `fit` → `skipped`.
  - `api.pipeline_run.run_pipeline(query: str, progress=None) -> tuple[transit, stellar, ml, verdict, pdf_path, tex_path]` — `star` (get_stellar_parameters), hattın kodları, `classify` (ML + decide), `note` (PDF) bildirir; sinyal yoksa `classify`, `note` → `skipped`. Ağır modüller fonksiyon içinde içe aktarılır.
- [ ] **Step 1: Failing testleri yaz** — `tests/synth.py`'deki `make_lc` ile `analyze_segments([lc], "Kepler", "SYN", SUN, fast=True, output_dir=tmp_path, progress=rec)`:
  - `test_progress_detected`: `rec` olaylarından kod sırası `["search","checks","difference_image","fit"]`, her biri `start` sonra `done` ya da (difference_image) `skipped`.
  - `test_progress_no_signal`: düz gürültü → `search` done; `checks`, `difference_image`, `fit` `skipped`; başka olay yok.
  - `test_progress_default_none_unchanged`: `progress` verilmeden aynı anahtarlar döner (mevcut uçtan uca test zaten kapsar; burada yalnız çağrının hata vermediği).
  - `test_live_slug`: `live_slug("kepler 5") == "live-kepler-5"`, `live_slug("KIC 8191672") == "live-kic-8191672"`, `live_slug("TOI-700 d") == "live-toi-700-d"`.
  - `test_run_pipeline_reports_star_classify_note`: `api.pipeline_run` içindeki içe aktarmalar monkeypatch'lenmiş sahtelerle (tespit var) → kodlar `star, …, classify, note` sırasıyla; tespit yok → `classify`, `note` `skipped`.
- [ ] **Step 2: Çalıştır** — `PYTHONIOENCODING=utf-8 python -m pytest tests/test_progress_events.py -q` → FAIL.
- [ ] **Step 3: Uygula.** `scripts/build_demo.py` `run_pipeline`'ı kullanır (testleri `run=` enjeksiyonuyla değişmeden geçer).
- [ ] **Step 4: Çalıştır** — yeni testler PASS; tam Python takımı yeşil (arka planda).
- [ ] **Step 5: Commit** — `feat(analiz): canlı mod için adım bildirimi ve ortak hat çağrısı`

---

### Task 2: Çalışan süreç (`api/live_worker.py`)

**Files:**
- Create: `api/live_worker.py`, `tests/test_live_worker.py`
- Modify: `api/package.py` (`build_package(..., files=None, mode="recorded")`; `meta.mode = mode`), `.gitignore` (`live/`)

**Interfaces:**
- Consumes: Task 1 `run_pipeline`, `live_slug`; `api.package.build_package`, `to_json`; `scripts.build_demo._code_commit`, `_now`.
- Produces:
  - `run_job(target: str, slug: str, live_root: Path, events_path: Path, run=run_pipeline) -> int` (çıkış kodu: 0 başarı, 1 hata).
  - Olay dosyası: satır başına JSON, her satır `flush` edilir: `{"event":"step","code":…,"state":"start|done|skipped"}`, sonunda `{"event":"done","slug":…}` ya da `{"event":"error","code":"not_found|network|internal"}`.
  - Hata eşlemesi: `fetch_light_curves`'in "uygun ışık eğrisi bulunamadı" `ValueError`'ı → `not_found`; `requests`/`urllib`/`ConnectionError`/`TimeoutError`/astroquery bağlantı hataları → `network`; diğer her şey → `internal`. Traceback yalnızca stderr'e (sunucu günlüğü).
  - Geçici önbellek: iş başına `tempfile.mkdtemp(prefix="astrai-live-")`; `lightkurve.conf.cache_dir` ve astroquery önbellek dizini oraya yönlendirilir (çalışan süreç içinde, hat içe aktarılmadan önce ortam/konfig ile); `finally` ile silinir. Inşa eden yönlendirmenin gerçekten tuttuğunu Task 7'deki gerçek çalıştırmada doğrular; tutmazsa geçici `download_dir`'i `fetch_light_curves`/`load_tpf_cubes`/`fetch_tpf` çağrılarına geçiren yedek uygulanır.
  - Atomik yazma: paket + PDF/TeX önce `live/.tmp-<slug>-<pid>/`'e, sonra eski `live/<slug>/` (varsa) yerine `os.replace` ile taşınır; hata/iptalde geçici dizin silinir, eski sonuç kalır.
  - Paket: `build_package(..., meta={slug, generated_at, code_commit}, files=…, mode="live")`, `llm=None`.
  - CLI: `python -m api.live_worker --target "<ad>" --slug <slug> --live-root <dir> --events <file>`.
- [ ] **Step 1: Failing testler** (`tmp_path`, sahte `run`):
  - `test_success_writes_package_and_events`: olaylar `step…` + `done`; `live/<slug>/package.json` `meta.mode == "live"`, `llm is None`; dönüş 0.
  - `test_not_found_maps_error`: sahte `run` `ValueError("HATA: 'X' için arşivde uygun ışık eğrisi bulunamadı.")` → son olay `{"event":"error","code":"not_found"}`, paket yok, dönüş 1.
  - `test_network_and_internal_codes`: `ConnectionError` → `network`; `RuntimeError` → `internal`.
  - `test_failure_keeps_previous_result`: önceden var olan `live/<slug>/package.json` hata sonrası bayt bayt aynı.
  - `test_temp_cache_removed`: başarı ve hata sonrası `astrai-live-` önekli geçici dizin kalmaz (sahte `run` dizinin varlığını kontrol eder).
  - `test_build_package_mode_default`: `build_package(...)` varsayılan `mode == "recorded"`.
- [ ] **Step 2: Çalıştır** — `python -m pytest tests/test_live_worker.py -q` → FAIL.
- [ ] **Step 3: Uygula.**
- [ ] **Step 4: Çalıştır** — PASS; `tests/test_api_package.py`, `tests/test_build_demo.py` yeşil.
- [ ] **Step 5: Commit** — `feat(api): canlı analiz çalışan süreci`

---

### Task 3: İş yöneticisi (`api/live_jobs.py`)

**Files:**
- Create: `api/live_jobs.py`, `tests/test_live_jobs.py`

**Interfaces:**
- Consumes: Task 2 olay biçimi ve CLI.
- Produces:
  - `STEP_CODES = ("star","download","search","checks","difference_image","fit","classify","note")`.
  - `class LiveJobs(live_root: Path, events_root: Path, command: Callable[[str, str, Path], list[str]] = default_command, timeout_s: float = 1200)`:
    - `start(target: str, slug: str) -> dict` (iş özeti); çalışan iş varsa `BusyError(job_id)`.
    - `get(job_id: str) -> dict | None` — olay dosyasını okuyup durumu günceller: `{"job_id","target","slug","state": "running|done|failed|cancelled","started_at","steps":[{"code","state"}],"error_code"}`; adımlar `STEP_CODES` sırasında, olay gelmemiş olanlar `pending`, `start` gelmiş `running`.
    - `cancel(job_id: str) -> dict | None` — süreç ağacını öldürür (Windows: `taskkill /PID <pid> /T /F`; diğer: süreç grubu `SIGKILL`), `state="cancelled"`, `error_code="cancelled"`.
    - Zaman aşımı: `get` çağrısında süre `timeout_s`'yi aştıysa ağaç öldürülür, `failed` + `timeout`.
    - Süreç çıktı kodu ≠ 0 ve `done`/`error` olayı yoksa → `failed` + `internal`.
  - `default_command(target, slug, events)` → `[sys.executable, "-m", "api.live_worker", "--target", target, "--slug", slug, "--live-root", str(live_root), "--events", str(events)]`, `cwd` = repo kökü, `stdout`/`stderr` iş başına günlük dosyasına.
  - `job_id` = `uuid4().hex[:12]`.
- [ ] **Step 1: Failing testler** — sahte komut: küçük bir Python betiği (`tests/fake_live_worker.py`) argümanla davranış seçer (`ok`, `error`, `crash`, `sleep`, `spawn_child_sleep`):
  - `test_lifecycle_done`: `start` → `get` birkaç kez → `done`, tüm adımlar `done`/`skipped`.
  - `test_busy`: `sleep` çalışırken ikinci `start` → `BusyError` (iş kimliğiyle).
  - `test_error_code_passthrough`: `error` (not_found) → `failed`, `error_code == "not_found"`.
  - `test_crash_is_internal`: olay yazmadan çıkış kodu 3 → `failed`, `internal`.
  - `test_cancel_kills_tree`: `spawn_child_sleep` (alt süreç açar, pid'ini olay dosyasına yazar) → `cancel` → hem ana hem alt süreç 5 sn içinde yok (`psutil` yoksa `os.kill(pid, 0)`/`tasklist` ile kontrol).
  - `test_timeout`: `timeout_s=1`, `sleep` → `failed`, `timeout`, ağaç ölü.
  - `test_unknown_job`: `get("nope") is None`.
- [ ] **Step 2: Çalıştır** — FAIL.
- [ ] **Step 3: Uygula.**
- [ ] **Step 4: Çalıştır** — PASS (testler toplam < 30 sn).
- [ ] **Step 5: Commit** — `feat(api): canlı iş yöneticisi (süreç, ilerleme, iptal, zaman aşımı)`

---

### Task 4: API uç noktaları

**Files:**
- Modify: `api/main.py`, `tests/test_api_main.py`
- Create: `tests/test_api_live.py`

**Interfaces:**
- Consumes: Task 3 `LiveJobs`, `BusyError`; Task 1 `target_names.live_slug` (hafif modül; catalog_engine'i içe aktarmaz).
- Produces:
  - `create_app(demo_root=None, live_root=None, jobs=None)`; `live_root` varsayılanı repo kökü `live/`.
  - `POST /api/live` gövde `{"target": str}` → 202 `{"job_id","slug"}`; ad `^[A-Za-z0-9][A-Za-z0-9 ._+-]{0,39}$` dışında → 422 `{"detail":"invalid_target"}`; çalışan iş → 409 `{"detail":"busy","job_id":…}`.
  - `GET /api/live/{job_id}` → iş özeti; yok → 404 `{"detail":"unknown_job"}`. `DELETE /api/live/{job_id}` → iptal edilmiş özet; yok → 404.
  - `GET /api/targets` → demo öğeleri (`source:"demo"`) + `live/*/package.json` öğeleri (`source:"live"`, `role:null`, `slug`, `target`, `mission`, `status_code`, `generated_at`), canlılar `generated_at` azalan.
  - `GET /api/targets/{slug}` ve `/files/{kind}`: `live-` önekli slug `live_root`'tan okunur (önbelleğe alınmaz; her istekte okunur — tazelenebilir); slug hâlâ regex + kök içi yol kontrolünden geçer.
  - `GET /api/health` → `{"ok":true,"mode":"demo","live":true}`.
  - `api/main.py` hâlâ bilim modüllerini içe aktarmaz (test: `sys.modules`'da `transit_analyzer`, `lightkurve`, `pandas` yok).
- [ ] **Step 1: Failing testler** (sahte `LiveJobs` ya da `tests/fake_live_worker.py` komutlu gerçek `LiveJobs`, `tmp_path` kökleri):
  - başlat → 202; durum yoklama → `done`; `/api/targets` canlı öğeyi `source:"live"` ile içerir; `/api/targets/live-x` paketi döner.
  - ikinci başlatma → 409 + `job_id`; bitince yeni başlatma 202.
  - geçersiz adlar (`"../x"`, `"a"*41`, `"x;y"`, `"x\ny"`, `""`) → 422 ve hiçbir süreç/dizin yok.
  - bilinmeyen iş → 404; iptal → `cancelled`.
  - demo uç noktaları değişmeden çalışır (mevcut testler yeşil); hafif içe aktarma testi.
- [ ] **Step 2: Çalıştır** — FAIL.
- [ ] **Step 3: Uygula.**
- [ ] **Step 4: Çalıştır** — `tests/test_api_main.py tests/test_api_live.py` PASS.
- [ ] **Step 5: Commit** — `feat(api): canlı analiz uç noktaları ve canlı hedeflerin listelenmesi`

---

### Task 5: Web — tipler, istemci, seçicide yeni hedef girişi

**Files:**
- Modify: `web/lib/types.ts`, `web/lib/api.ts`, `web/lib/i18n/{en,tr}.ts`, `web/components/analysis/target-picker.tsx`, `web/components/site-header.tsx` (rozet)
- Create/extend tests: `web/lib/api.test.ts`, `web/components/analysis/target-picker.test.tsx`

**Interfaces:**
- Consumes: Task 4 uç noktaları.
- Produces:
  - Tipler: `StepCode`, `StepState = "pending"|"running"|"done"|"skipped"`, `LiveJob {job_id, target, slug, state: "running"|"done"|"failed"|"cancelled", started_at, steps: {code, state}[], error_code: "not_found"|"network"|"cancelled"|"timeout"|"internal"|null}`; `DemoTarget.source: "demo"|"live"` (adı aynı kalır); `Package.meta.mode: "recorded"|"live"`; `Health.live?: boolean`.
  - İstemci: `startLive(target): Promise<{job_id, slug} | {busy: string}>` (409 → `{busy: job_id}`; 422 → `ApiError`), `getLiveJob(id): Promise<LiveJob | null>`, `cancelLive(id): Promise<LiveJob | null>`.
  - `normalizeTargetName(name)` + `liveSlug(name)` TS karşılıkları (Python ile aynı kurallar; aynı test vakaları).
  - Seçici: arama kutusuna yazılan metin hiçbir hedefle eşleşmezse en altta "Analyze “{name}” live" öğesi; normalize ad bir demo `target`'ına ya da var olan canlı slug'a eşleşirse o hedef öne çıkar ve canlı öğe "Run “{name}” live anyway" olur. Seçilince `startLive` → `/live/{job_id}`; `{busy}` → `/live/{busy}`. Listede canlı hedefler "Live" etiketli ayrı grupta.
  - Başlık rozeti: `health.live` → "Live mode" / "Canlı mod"; değilse mevcut "Recorded demo".
- [ ] **Step 1: Failing testler** — `liveSlug` Python vakalarıyla aynı; `startLive` 202/409/422 eşlemeleri (`fetch` sahtesi); seçicide eşleşmeyen ad → canlı öğe görünür ve tıklanınca `startLive("Kepler-5")` çağrılır; "kepler 10" yazılınca demo Kepler-10 öne çıkar ve öğe "live anyway" olur.
- [ ] **Step 2: Çalıştır** — `cd web && npm test` → FAIL.
- [ ] **Step 3: Uygula** (`antislop` becerisi yüklenir; metinler EN+TR, nesnel).
- [ ] **Step 4: Çalıştır** — test, typecheck, lint, build.
- [ ] **Step 5: Commit** — `feat(web): canlı analiz istemcisi ve seçicide yeni hedef girişi`

---

### Task 6: Web — ilerleme ekranı, canlı rozet, yeniden çalıştırma

**Files:**
- Create: `web/app/(site)/live/[jobId]/page.tsx`, `web/components/live/live-progress.tsx` (+ test), `web/components/analysis/run-live-button.tsx` (+ test)
- Modify: `web/components/analysis/analysis-view.tsx`, `verdict-header.tsx` (rozet metni), `web/lib/i18n/{en,tr}.ts`

**Interfaces:**
- Consumes: Task 5 istemci ve tipleri.
- Produces:
  - `LiveProgress({ jobId })` (istemci bileşeni): 1 sn'de bir `getLiveJob`; hedef adı, durum, geçen süre (`started_at`'ten, saniyede güncellenen metin), sekiz adımın listesi (pending/running/done/skipped — durum renkleri değil nötr işaretler; running için hareket yok, yalnız işaret ve "running" metni), "Cancel" düğmesi (`cancelLive`). `done` → `router.replace("/analysis/" + slug)`. `failed` → hata koduna göre nesnel cümle + "Try again" (aynı adla `startLive`). `cancelled` → "Analysis cancelled." + hedef listesine bağlantı. `null` (iş bilinmiyor) → "This analysis is no longer tracked; the server may have restarted." + listeye bağlantı. API kapalı → `ApiUnavailable`.
  - Hata cümleleri (EN): `not_found` "No Kepler or TESS light curve was found for this name in the MAST archive."; `network` "The MAST archive could not be reached."; `timeout` "The analysis stopped after 20 minutes."; `internal` "The analysis stopped with an internal error; details are in the server log." TR karşılıkları.
  - Başlangıç notu: "Live analyses usually take 1–3 minutes."
  - Analiz sayfası: `meta.mode === "live"` → kayıt satırı "Live analysis · {date} · code {commit}"; canlı hedefte `RunLiveButton` "Run again"; demo hedefte "Run live anyway" (aynı `target` adıyla).
- [ ] **Step 1: Failing testler** — `LiveProgress` sahte yoklama dizisiyle: running → adımlar doğru; done → yönlendirme çağrılır; failed `not_found` → cümle; cancel düğmesi `cancelLive` çağırır; `null` → "no longer tracked"; demo paketinde "Run live anyway", canlıda "Run again".
- [ ] **Step 2: Çalıştır** — FAIL.
- [ ] **Step 3: Uygula.**
- [ ] **Step 4: Çalıştır** — test, typecheck, lint, build.
- [ ] **Step 5: Commit** — `feat(web): canlı analiz ilerleme ekranı ve yeniden çalıştırma`

---

### Task 7: Uçtan uca gerçek çalıştırma, README

**Files:**
- Modify: `README.md`, `README.en.md` (web bölümü: canlı mod paragrafı ve "Run locally" notu)

- [ ] **Step 1: Tam doğrulama** — Python takımı (arka planda) ve web takımı yeşil.
- [ ] **Step 2: Gerçek canlı çalıştırma** — `cd web && npm run dev` (arka planda); yerleşik tarayıcıda seçiciden "Kepler-5" → ilerleme ekranında adımlar sırayla ilerler → sonuç sayfası açılır, "Live analysis" rozeti; listede "Live" grubunda görünür; sunucu yeniden başlatılınca hâlâ listelenir. `live/live-kepler-5/package.json` var; `%TEMP%` altında `astrai-live-` dizini kalmamış ve `~/.lightkurve` önbelleği çalıştırmadan önce/sonra aynı boyutta (yönlendirme tutuyor; tutmuyorsa Task 2'deki yedeği uygula ve tekrar dene). İptal: ikinci bir hedefi başlat, "Cancel" → `cancelled`, görev yöneticisinde artık python alt süreci yok. Hatalı ad ("Kepler-999999") → `not_found` cümlesi.
- [ ] **Step 3: README** — iki dilde 2–3 cümle: canlı analiz arayüzden başlatılır, anahtar gerekmez, internet (MAST) gerekir, sonuçlar `live/` altında saklanır; kalan "Run locally" adımları aynı. Gradio notu güncellenir (yeni analiz artık arayüzden de yapılabilir).
- [ ] **Step 4: Sunucuları durdur**, `live/`'in git'te görünmediğini doğrula (`git status`).
- [ ] **Step 5: Commit** — `docs(readme): canlı mod`
