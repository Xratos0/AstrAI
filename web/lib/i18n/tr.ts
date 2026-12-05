import type { Dict } from "./en";

export const tr: Dict = {
  common: {
    recordedDemo: "Kayıtlı demo",
    recordedDemoHint: "Sonuçlar canlı bir çalıştırmadan değil, daha önce kaydedilmiş analizlerden gelir.",
    notMeasured: "Ölçülmedi",
    notTested: "Test edilmedi",
    notApplicable: "Uygulanamaz",
    skipToContent: "İçeriğe geç",
  },
  nav: {
    label: "Ana menü",
    home: "AstrAI ana sayfa",
    analysis: "Analiz",
    benchmark: "Ölçüt sonuçları",
    howItWorks: "Nasıl çalışır",
  },
  settings: {
    language: "Dil",
    theme: "Tema",
    themeLight: "Açık",
    themeDark: "Koyu",
    themeSystem: "Sistem",
  },
  lang: {
    en: "English",
    tr: "Türkçe",
  },
  apiUnavailable: {
    title: "Python API çalışmıyor",
    body: "Başlatmak için {dir} klasöründe {command} komutunu çalıştırın.",
    retry: "Çalışmaya başlayınca bu sayfayı yenileyin.",
  },
  status: {
    no_signal: "Anlamlı sinyal yok",
    false_positive: "Sahte pozitif",
    fp_suspect: "Sahte pozitif şüphesi",
    candidate: "Aday",
    strong_candidate: "Kuvvetli aday",
    known_planet: "Bilinen gezegen",
    error: "Hata",
  },
  check: {
    result: {
      pass: "Geçti",
      fail: "Kaldı",
      untested: "Test edilmedi",
      not_applicable: "Uygulanamaz",
    },
  },
  analysis: {
    notFound: "Bu hedef için kayıtlı bir analiz yok.",
  },
};
