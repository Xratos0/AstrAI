// Scientific copy for the vetting checks and the one-sentence verdict. Kept apart from the UI
// dictionaries because every sentence makes a physical claim the project owner reviews.
// Rules: one sentence each, plain and modest, no emoji, no em dash, never "confirmed".

import type { Lang } from "./i18n";
import type { CheckCode } from "./types";

/** Display order follows vetting.vetting_checks. */
export const CHECK_CODES: readonly CheckCode[] = [
  "known_match",
  "odd_even",
  "half_period",
  "secondary",
  "centroid",
  "radius",
  "kepler_year",
  "a_rs",
  "snr",
  "ml_prob",
];

export interface CheckText {
  name: string;
  /** One sentence: what a failure of this check would mean physically. */
  why: string;
}

export const CHECK_COPY: Record<CheckCode, Record<Lang, CheckText>> = {
  known_match: {
    en: {
      name: "Catalogue match",
      why: "If the period matches a planet already catalogued for this star, the signal is most likely that known planet.",
    },
    tr: {
      name: "Katalog eşleşmesi",
      why: "Periyot bu yıldız için kataloglanmış bir gezegeninkiyle eşleşiyorsa, sinyal büyük olasılıkla o bilinen gezegendir.",
    },
  },
  odd_even: {
    en: {
      name: "Odd/even depth",
      why: "A significant depth difference between odd and even transits points to an eclipsing binary whose true period is twice the detected one.",
    },
    tr: {
      name: "Tek-çift derinlik",
      why: "Tek ve çift numaralı geçişler arasında anlamlı bir derinlik farkı, gerçek periyodu bulunanın iki katı olan bir örten çift yıldıza işaret eder.",
    },
  },
  half_period: {
    en: {
      name: "Half-period alias",
      why: "A signal in only every other transit window means the true period may be twice as long as the detected one.",
    },
    tr: {
      name: "Yarım periyot",
      why: "Sinyalin her iki geçiş penceresinden yalnızca birinde görünmesi, gerçek periyodun bulunanın iki katı olabileceği anlamına gelir.",
    },
  },
  secondary: {
    en: {
      name: "Secondary eclipse",
      why: "An eclipse at phase 0.5 deeper than 10% of the transit means the companion gives off substantial light of its own, as a star does.",
    },
    tr: {
      name: "İkincil tutulma",
      why: "Faz 0.5'te geçiş derinliğinin %10'undan derin bir tutulma, yoldaşın bir yıldız gibi kayda değer miktarda kendi ışığını yaydığını gösterir.",
    },
  },
  centroid: {
    en: {
      name: "Centroid offset",
      why: "If the dimming is located away from the target star, in the difference image or as a centroid shift during transit, the signal most likely comes from a nearby star.",
    },
    tr: {
      name: "Centroid ofseti",
      why: "Sönükleşme fark görüntüsünde ya da geçiş sırasındaki ışık merkezi kaymasında hedef yıldızdan uzakta görünüyorsa, sinyal büyük olasılıkla yakındaki başka bir yıldızdan gelir.",
    },
  },
  radius: {
    en: {
      name: "Planet radius",
      why: "A radius above 25 R⊕ (about 2.2 Jupiter radii) exceeds even the most inflated known planets and suggests a stellar-size companion.",
    },
    tr: {
      name: "Gezegen yarıçapı",
      why: "25 R⊕'yi (yaklaşık 2.2 Jüpiter yarıçapı) aşan bir yarıçap, bilinen en şişkin gezegenlerden bile büyüktür ve yıldız boyutunda bir yoldaşa işaret eder.",
    },
  },
  kepler_year: {
    en: {
      name: "Kepler orbital year",
      why: "A period close to Kepler's 372.5-day orbit around the Sun can come from instrumental systematics that repeat once per spacecraft orbit.",
    },
    tr: {
      name: "Kepler yörünge yılı",
      why: "Kepler'in Güneş çevresindeki 372.5 günlük yörüngesine yakın bir periyot, her uydu yörüngesinde bir kez tekrarlayan aletsel sistematiklerden kaynaklanabilir.",
    },
  },
  a_rs: {
    en: {
      name: "Orbit scale a/R*",
      why: "An a/R* below 1.5 puts the orbit almost at the stellar surface, which fits a contact binary better than a planet.",
    },
    tr: {
      name: "Yörünge ölçeği a/R*",
      why: "1.5'in altındaki bir a/R*, yörüngeyi neredeyse yıldız yüzeyine yerleştirir; bu, bir gezegenden çok temas eden bir çift yıldızla uyumludur.",
    },
  },
  snr: {
    en: {
      name: "Signal-to-noise",
      why: "Below a signal-to-noise ratio of 10 the transit is too weak to characterise robustly, so the status cannot rise above Candidate.",
    },
    tr: {
      name: "Sinyal-gürültü oranı",
      why: "Sinyal-gürültü oranı 10'un altındayken geçiş güvenilir biçimde nitelendirilemeyecek kadar zayıftır, bu yüzden statü Aday'ın üstüne çıkamaz.",
    },
  },
  ml_prob: {
    en: {
      name: "Classifier probability",
      why: "A planet probability below 50% means the classifier disagrees; it is advisory and can only limit the status to Candidate.",
    },
    tr: {
      name: "Sınıflandırıcı olasılığı",
      why: "%50'nin altındaki bir gezegen olasılığı sınıflandırıcının katılmadığını gösterir; danışma niteliğindedir ve statüyü en fazla Aday ile sınırlayabilir.",
    },
  },
};

/** Qualifiers for a passed secondary-eclipse value (check-format secondaryNote). {pct} is the depth limit. */
export const SECONDARY_NOTE: Record<Lang, { shallow: string; noDip: string }> = {
  en: {
    shallow: "Significant, but shallower than {pct}% of the transit depth",
    noDip: "No dip at phase 0.5",
  },
  tr: {
    shallow: "Anlamlı, ancak geçiş derinliğinin %{pct}'undan sığ",
    noDip: "Faz 0.5'te düşüş yok",
  },
};

/** Name of the centroid check when the pipeline measured an in-transit shift (no difference image). */
export const CENTROID_SHIFT_NAME: Record<Lang, string> = {
  en: "Centroid shift",
  tr: "Centroid kayması",
};

/**
 * One-sentence verdicts. Placeholders: {planet}, {value} (formatted with unit), {limit}, {check}, {status}.
 * Keys: a status for statuses that need no determining check, a check code (or centroid_shift)
 * for the check that set the status, "untested" and the "generic" fallback.
 */
export const VERDICT_COPY: Record<Lang, Record<string, string>> = {
  en: {
    known_planet: "Period matches the catalogued planet {planet}.",
    strong_candidate: "No check failed or went untested.",
    no_signal: "No periodic transit was found above the detection threshold (SNR ≥ 7.1).",
    odd_even: "Odd and even transits differ in depth at {value} significance, a sign of an eclipsing binary at twice the period.",
    secondary: "A secondary eclipse at phase 0.5 ({value}) points to a self-luminous companion rather than a planet.",
    centroid: "The dimming is centred {value} from the target star, so the signal likely comes from another source.",
    centroid_shift: "The light centroid shifts by {value} during transit, so the signal may come from a nearby star.",
    radius: "The estimated radius of {value} is too large for a planet and suggests a stellar-size companion.",
    kepler_year: "The period of {value} is close to Kepler's 372.5-day orbit, where instrumental systematics repeat.",
    a_rs: "The fitted a/R* of {value} puts the orbit almost at the stellar surface, as in a contact binary.",
    half_period: "Only every other transit window shows a signal, so the true period may be twice as long and the status stays at Candidate.",
    snr: "The signal-to-noise ratio of {value} is below {limit}, too weak to characterise robustly, so the status stays at Candidate.",
    ml_prob: "No false-positive check failed, but the classifier's planet probability of {value} is below {limit}, which limits the status to Candidate.",
    untested: "The {check} check could not be run, so the status stays at Candidate.",
    generic: "The rule-based checks set the status to {status}.",
  },
  tr: {
    known_planet: "Periyot, kataloglanmış {planet} gezegeninin periyoduyla eşleşiyor.",
    strong_candidate: "Başarısız olan ya da test edilemeyen hiçbir test yok.",
    no_signal: "Tespit eşiğinin (SNR ≥ 7.1) üzerinde periyodik bir geçiş bulunamadı.",
    odd_even: "Tek ve çift geçişlerin derinlikleri {value} anlamlılıkla farklı; bu, periyodun iki katında bir örten çift belirtisidir.",
    secondary: "Faz 0.5'teki ikincil tutulma ({value}), gezegen yerine kendi ışığını yayan bir yoldaşa işaret ediyor.",
    centroid: "Sönükleşmenin merkezi hedef yıldızdan {value} uzakta, bu yüzden sinyal büyük olasılıkla başka bir kaynaktan geliyor.",
    centroid_shift: "Işık merkezi geçiş sırasında {value} kayıyor; sinyal yakındaki bir yıldızdan geliyor olabilir.",
    radius: "Tahmin edilen {value} yarıçap bir gezegen için fazla büyük ve yıldız boyutunda bir yoldaşa işaret ediyor.",
    kepler_year: "{value} periyot, Kepler'in 372.5 günlük yörüngesine yakın; bu aralıkta aletsel sistematikler tekrarlar.",
    a_rs: "Uydurulan a/R* = {value}, yörüngeyi neredeyse yıldız yüzeyine yerleştiriyor; bu, temas eden bir çift yıldıza benziyor.",
    half_period: "Her iki geçiş penceresinden yalnızca birinde sinyal var; gerçek periyot iki kat uzun olabilir ve statü Aday'da kalıyor.",
    snr: "Sinyal-gürültü oranı {value}, {limit} sınırının altında; güvenilir nitelendirme için zayıf olduğundan statü Aday'da kalıyor.",
    ml_prob: "Sahte pozitif testlerinin hiçbiri başarısız olmadı, ancak sınıflandırıcının gezegen olasılığı {value} ile {limit} sınırının altında ve statüyü Aday ile sınırlıyor.",
    untested: "{check} testi yapılamadı, bu yüzden statü Aday'da kalıyor.",
    generic: "Kural tabanlı testler statüyü {status} olarak belirledi.",
  },
};
